-- FloodCut optional PostGIS storage.
-- Apply with: make db-init   (psql -f api/db/schema.sql)

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;

-- Region bundles, full fidelity (the doc is the source of truth; spatial
-- tables below are a normalized projection for PostGIS/pgRouting queries).
CREATE TABLE IF NOT EXISTS regions (
  id   text PRIMARY KEY,
  doc  jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS nodes (
  id        bigserial PRIMARY KEY,
  region_id text NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  key       text NOT NULL,
  label     text,
  type      text,
  geom      geometry(Point, 4326),
  UNIQUE(region_id, key)
);
CREATE INDEX IF NOT EXISTS nodes_geom_idx ON nodes USING GIST (geom);

CREATE TABLE IF NOT EXISTS edges (
  id           bigserial PRIMARY KEY,
  region_id    text NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  a            text NOT NULL,
  b            text NOT NULL,
  min_cost     double precision NOT NULL,  -- travel minutes
  name         text,
  rp           text,                       -- impact point gating closure (nullable)
  geom         geometry(LineString, 4326),
  -- pgRouting columns
  source       bigint,
  target       bigint,
  cost         double precision,
  reverse_cost double precision
);
CREATE INDEX IF NOT EXISTS edges_geom_idx ON edges USING GIST (geom);
CREATE INDEX IF NOT EXISTS edges_region_idx ON edges (region_id);

CREATE TABLE IF NOT EXISTS impacts (
  id         bigserial PRIMARY KEY,
  region_id  text NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  key        text NOT NULL,
  gauge_key  text NOT NULL,
  thr        double precision NOT NULL,   -- modeled or published threshold (ft)
  kind       text,
  confidence text,
  title      text,
  doc        jsonb,
  geom       geometry(Point, 4326),
  UNIQUE(region_id, key)
);
CREATE INDEX IF NOT EXISTS impacts_geom_idx ON impacts USING GIST (geom);

CREATE TABLE IF NOT EXISTS observations (
  id        bigserial PRIMARY KEY,
  region_id text NOT NULL,
  gauge_key text NOT NULL,
  value     double precision NOT NULL,
  ts        timestamptz NOT NULL,
  source    text NOT NULL
);
CREATE INDEX IF NOT EXISTS obs_idx ON observations (region_id, gauge_key, id DESC);

CREATE TABLE IF NOT EXISTS forecasts (
  id        bigserial PRIMARY KEY,
  region_id text NOT NULL,
  gauge_key text NOT NULL,
  issued    timestamptz NOT NULL,
  series    jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS source_runs (
  id         bigserial PRIMARY KEY,
  source     text NOT NULL,
  status     text NOT NULL,        -- ok | error | stale | fallback
  fetched_at timestamptz NOT NULL,
  detail     jsonb
);

CREATE TABLE IF NOT EXISTS raw_cache (
  id         bigserial PRIMARY KEY,
  source     text NOT NULL,
  fetched_at timestamptz NOT NULL,
  url        text NOT NULL,
  payload    jsonb NOT NULL
);

-- ---------------------------------------------------------------------------
-- RTFI point -> nearest road segment (matching), e.g.:
--   SELECT id, name, ST_DistanceSphere(geom, ST_SetSRID(ST_MakePoint(:lon,:lat),4326)) d
--   FROM edges WHERE region_id = :region
--   ORDER BY geom <-> ST_SetSRID(ST_MakePoint(:lon,:lat),4326) LIMIT 1;

-- ---------------------------------------------------------------------------
-- pgRouting: build vertex ids then route with closures excluded.
CREATE OR REPLACE FUNCTION floodcut_rebuild_topology(p_region text)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  UPDATE edges e SET
    source = n1.id, target = n2.id,
    cost = e.min_cost, reverse_cost = e.min_cost
  FROM nodes n1, nodes n2
  WHERE e.region_id = p_region
    AND n1.region_id = p_region AND n1.key = e.a
    AND n2.region_id = p_region AND n2.key = e.b;
END $$;

-- Shortest path from node key to node key, excluding edges whose rp is in
-- p_closed (the set of impact points that have crossed their threshold).
CREATE OR REPLACE FUNCTION floodcut_route(
  p_region text, p_from text, p_to text, p_closed text[]
) RETURNS TABLE (a text, b text, minutes double precision)
LANGUAGE plpgsql AS $$
DECLARE v_from bigint; v_to bigint;
BEGIN
  PERFORM floodcut_rebuild_topology(p_region);
  SELECT id INTO v_from FROM nodes WHERE region_id=p_region AND key=p_from;
  SELECT id INTO v_to   FROM nodes WHERE region_id=p_region AND key=p_to;
  RETURN QUERY
  SELECT e.a, e.b, e.min_cost
  FROM pgr_dijkstra(
    format('SELECT id, source, target, cost, reverse_cost FROM edges '
           'WHERE region_id=%L AND (rp IS NULL OR NOT (rp = ANY (%L::text[])))',
           p_region, p_closed),
    v_from, v_to, directed := false) AS r
  JOIN edges e ON e.id = r.edge
  WHERE r.edge <> -1
  ORDER BY r.seq;
END $$;
