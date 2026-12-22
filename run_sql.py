"""Run SQL from a file against fab_yield.db and print aligned tables."""

import os
import sqlite3
import sys

DB_PATH = "fab_yield.db"


def format_cell(value):
    if value is None:
        return "NULL"
    return str(value)


def print_table(headers, rows):
    display_rows = [[format_cell(cell) for cell in row] for row in rows]
    widths = [len(str(header)) for header in headers]
    for row in display_rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def render(values):
        cells = [str(values[i]).ljust(widths[i]) for i in range(len(values))]
        return "| " + " | ".join(cells) + " |"

    separator = "+-" + "-+-".join("-" * width for width in widths) + "-+"
    print(separator)
    print(render(headers))
    print(separator)
    for row in display_rows:
        print(render(row))
    print(separator)
    print(f"{len(rows)} row(s)")


def split_statements(sql_text):
    statements = []
    current = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statement = "\n".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
    leftover = "\n".join(current).strip()
    if leftover:
        statements.append(leftover)
    return statements


def main():
    if len(sys.argv) != 2:
        print("Usage: python run_sql.py query.sql")
        sys.exit(1)

    sql_path = sys.argv[1]
    if not os.path.exists(sql_path):
        print(f"SQL file not found: {sql_path}")
        sys.exit(1)
    if not os.path.exists(DB_PATH):
        print(f"Database not found: {DB_PATH}")
        print("Run python build_db.py first.")
        sys.exit(1)

    with open(sql_path, encoding="utf-8") as handle:
        sql_text = handle.read()

    statements = split_statements(sql_text)
    if not statements:
        print("query.sql is empty. Write a SQL query and run again.")
        sys.exit(0)

    conn = sqlite3.connect(DB_PATH)
    try:
        for index, statement in enumerate(statements, start=1):
            if len(statements) > 1:
                print(f"-- statement {index} --")
            cursor = conn.execute(statement)
            if cursor.description is None:
                conn.commit()
                print(f"{cursor.rowcount} row(s) affected")
            else:
                headers = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                print_table(headers, rows)
            if index != len(statements):
                print()
    except sqlite3.Error as exc:
        print(f"SQL error: {exc}")
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
