from google.cloud import bigquery


def load(
    client: bigquery.Client,
    project: str,
    dataset: str,
    table_name: str,
    rows: list[dict],
) -> None:
    if not rows:
        print(f"No records for {table_name}, skipping BigQuery load")
        return

    table_id = f"{project}.{dataset}.{table_name}"
    errors = client.insert_rows_json(
        table_id,
        rows,
        row_ids=[None] * len(rows),
    )
    if errors:
        raise RuntimeError(f"BigQuery insert errors for {table_name}: {errors}")

    print(f"Loaded {len(rows)} rows into {table_id}")
