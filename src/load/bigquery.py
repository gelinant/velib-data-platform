from google.cloud import bigquery

SCHEMA = [
    bigquery.SchemaField("table_name", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("ingested_at", "TIMESTAMP", mode="REQUIRED"),
    bigquery.SchemaField("record_count", "INT64"),
    bigquery.SchemaField("size_bytes", "INT64"),
    bigquery.SchemaField("payload", "JSON"),
]


def load(
    client: bigquery.Client,
    project: str,
    dataset: str,
    table_name: str,
    gcs_uri: str,
) -> None:
    table_id = f"{project}.{dataset}.{table_name}"
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        schema=SCHEMA,
        create_disposition=bigquery.CreateDisposition.CREATE_IF_NEEDED,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        time_partitioning=bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY,
            field="ingested_at",
        ),
    )
    job = client.load_table_from_uri(gcs_uri, table_id, job_config=job_config)
    job.result()
    print(f"Loaded {job.output_rows} row(s) into {table_id} from {gcs_uri}")
