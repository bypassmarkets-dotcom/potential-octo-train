import duckdb
c=duckdb.connect();c.execute("INSTALL httpfs;LOAD httpfs;INSTALL spatial;LOAD spatial;SET s3_region='us-west-2';SET memory_limit='700MB';SET threads=4")
c.execute("""COPY (SELECT id, sources[1].dataset AS src, height, num_floors, ST_AsText(geometry) AS wkt FROM read_parquet('s3://overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/*') WHERE bbox.xmin>103.27 AND bbox.xmax<103.71 AND bbox.ymin>16.76 AND bbox.ymax<17.27) TO 'buildings.csv' (HEADER)""")
print(c.execute("select src,count(*),count(height) from 'buildings.csv' group by 1").fetchall())
