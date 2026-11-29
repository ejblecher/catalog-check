"""Reproducible SQL control-testing lab; entirely synthetic, no API calls."""
import sqlite3

# Each query returns exceptions rather than passing records. The fixed date makes
# the demonstration reproducible; it is not a real organization's policy.
CHECKS = {
    "Missing owner": "SELECT id FROM warehouse WHERE owner_id IS NULL ORDER BY id",
    "Unknown owner": """SELECT w.id FROM warehouse w LEFT JOIN stewards s ON w.owner_id = s.id
        WHERE w.owner_id IS NOT NULL AND s.id IS NULL ORDER BY w.id""",
    "Incomplete description": "SELECT id FROM warehouse WHERE length(trim(coalesce(description, ''))) < 20 ORDER BY id",
    "Invalid classification": "SELECT id FROM warehouse WHERE lower(trim(coalesce(classification, ''))) NOT IN ('public','internal','restricted') ORDER BY id",
    "Duplicate dataset name": """WITH names AS (SELECT lower(trim(name)) AS name_key FROM warehouse
        GROUP BY lower(trim(name)) HAVING count(*) > 1)
        SELECT w.id FROM warehouse w JOIN names n ON lower(trim(w.name)) = n.name_key ORDER BY w.id""",
    "Stale review": "SELECT id FROM warehouse WHERE reviewed IS NULL OR date(reviewed) IS NULL OR date(reviewed) < date('2026-11-28','-365 days') ORDER BY id",
    "Orphaned column": """SELECT c.id FROM warehouse_columns c LEFT JOIN warehouse w ON c.dataset_id = w.id
        WHERE w.id IS NULL ORDER BY c.id""",
    "Dataset without columns": """SELECT w.id
        FROM warehouse w LEFT JOIN warehouse_columns c ON w.id = c.dataset_id
        GROUP BY w.id HAVING count(c.id) = 0 ORDER BY w.id""",
    "Dataset missing in warehouse": """SELECT s.id FROM source_datasets s LEFT JOIN warehouse w ON s.id = w.id
        WHERE w.id IS NULL ORDER BY s.id""",
    "Unexpected warehouse dataset": """SELECT w.id FROM warehouse w LEFT JOIN source_datasets s ON s.id = w.id
        WHERE s.id IS NULL ORDER BY w.id""",
    "Changed dataset during ETL": """SELECT s.id FROM source_datasets s JOIN warehouse w ON s.id = w.id
        WHERE s.name IS NOT w.name OR s.owner_id IS NOT w.owner_id OR s.description IS NOT w.description
           OR s.classification IS NOT w.classification OR s.reviewed IS NOT w.reviewed ORDER BY s.id""",
    "Column missing in warehouse": """SELECT s.id FROM source_columns s LEFT JOIN warehouse_columns w ON s.id = w.id
        WHERE w.id IS NULL ORDER BY s.id""",
    "Unexpected warehouse column": """SELECT w.id FROM warehouse_columns w LEFT JOIN source_columns s ON s.id = w.id
        WHERE s.id IS NULL ORDER BY w.id""",
    "Changed column during ETL": """SELECT s.id FROM source_columns s JOIN warehouse_columns w ON s.id = w.id
        WHERE s.dataset_id IS NOT w.dataset_id OR s.name IS NOT w.name ORDER BY s.id""",
    "Report count mismatch": """WITH expected AS (SELECT w.id, count(c.id) AS n FROM warehouse w
        LEFT JOIN warehouse_columns c ON w.id = c.dataset_id GROUP BY w.id)
        SELECT e.id FROM expected e LEFT JOIN report r ON e.id = r.dataset_id
        WHERE r.dataset_id IS NULL OR e.n IS NOT r.column_count
        UNION SELECT r.dataset_id FROM report r LEFT JOIN expected e ON r.dataset_id = e.id
        WHERE e.id IS NULL ORDER BY 1""",
}

# Seeded reference exceptions, independent of the detection queries.
EXPECTED = {
    "Missing owner": [1], "Unknown owner": [2], "Incomplete description": [3],
    "Invalid classification": [4], "Duplicate dataset name": [5, 6], "Stale review": [7],
    "Orphaned column": [100001], "Dataset without columns": [5001], "Dataset missing in warehouse": [8],
    "Unexpected warehouse dataset": [5001], "Changed dataset during ETL": [9],
    "Column missing in warehouse": list(range(141, 161)),
    "Unexpected warehouse column": [100001], "Changed column during ETL": [181],
    "Report count mismatch": [10, 11, 9999],
}


def build_database(conn, inject=True):
    """Build source, warehouse and reporting stages. Keys are unique by design."""
    conn.executescript("""
        CREATE TABLE stewards(id INTEGER PRIMARY KEY);
        CREATE TABLE source_datasets(id INTEGER PRIMARY KEY, name TEXT, owner_id INTEGER,
            description TEXT, classification TEXT, reviewed TEXT);
        CREATE TABLE source_columns(id INTEGER PRIMARY KEY, dataset_id INTEGER, name TEXT);
        CREATE TABLE warehouse(id INTEGER PRIMARY KEY, name TEXT, owner_id INTEGER,
            description TEXT, classification TEXT, reviewed TEXT);
        CREATE TABLE warehouse_columns(id INTEGER PRIMARY KEY, dataset_id INTEGER, name TEXT);
        CREATE TABLE report(dataset_id INTEGER PRIMARY KEY, column_count INTEGER);
    """)
    conn.executemany("INSERT INTO stewards VALUES (?)", ((i,) for i in range(1, 501)))
    conn.executemany("INSERT INTO source_datasets VALUES (?,?,?,?,?,?)", (
        (i, f"dataset_{i}", (i-1)%500+1, f"Synthetic description for dataset {i}", "internal", "2026-10-01")
        for i in range(1, 5001)))
    conn.executemany("INSERT INTO source_columns VALUES (?,?,?)", (
        ((i-1)*20+j, i, f"column_{j}") for i in range(1, 5001) for j in range(1, 21)))
    if inject:
        # Metadata defects already present at the source, not ETL defects.
        conn.executescript("""
            UPDATE source_datasets SET owner_id=NULL WHERE id=1;
            UPDATE source_datasets SET owner_id=999 WHERE id=2;
            UPDATE source_datasets SET description='' WHERE id=3;
            UPDATE source_datasets SET classification='unknown' WHERE id=4;
            UPDATE source_datasets SET name='dataset_5' WHERE id=6;
            UPDATE source_datasets SET reviewed='2024-01-01' WHERE id=7;
        """)
    conn.executescript("""
        INSERT INTO warehouse SELECT * FROM source_datasets;
        INSERT INTO warehouse_columns SELECT * FROM source_columns;
        CREATE INDEX warehouse_columns_parent ON warehouse_columns(dataset_id);
    """)
    if inject:
        # Deliberate ingestion errors: loss, insertion, and changed values.
        conn.executescript("""
            DELETE FROM warehouse WHERE id=8;
            DELETE FROM warehouse_columns WHERE dataset_id=8;
            INSERT INTO warehouse VALUES (5001,'unexpected',1,'Synthetic unexpected dataset','internal','2026-10-01');
            UPDATE warehouse SET classification='public' WHERE id=9;
            INSERT INTO warehouse_columns VALUES (100001,9999,'orphan');
            UPDATE warehouse_columns SET name='wrong_name' WHERE id=181;
        """)
    conn.executescript("""
        INSERT INTO report SELECT w.id, count(c.id) FROM warehouse w
        LEFT JOIN warehouse_columns c ON w.id=c.dataset_id GROUP BY w.id;
    """)
    if inject:
        conn.executescript("""
            UPDATE report SET column_count=99 WHERE dataset_id=10;
            DELETE FROM report WHERE dataset_id=11;
            INSERT INTO report VALUES (9999,1);
        """)


def run_demo(inject=True):
    """Return exact exception IDs plus stage counts; close connection reliably."""
    conn = sqlite3.connect(":memory:")
    try:
        build_database(conn, inject)
        findings = {name: [row[0] for row in conn.execute(sql)] for name, sql in CHECKS.items()}
        counts = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                  for table in ("source_datasets", "source_columns", "warehouse", "warehouse_columns", "report")}
        return findings, counts
    finally:
        conn.close()


if __name__ == "__main__":
    findings, counts = run_demo()
    print(counts)
    for name, ids in findings.items():
        print(f"{name}: {len(ids)} exceptions; expected match: {ids == EXPECTED[name]}")
