import os

# Set required env vars at collection time, before any module-level reads
# in src/pipeline.py and src/extract/velib.py
os.environ.setdefault("RAW_BUCKET_NAME", "test-bucket")
os.environ.setdefault("GCP_PROJECT", "test-project")
os.environ.setdefault("BQ_DATASET_RAW", "raw_velib")
os.environ.setdefault("VELIB_EMAIL", "test@example.com")
os.environ.setdefault("VELIB_PASSWORD", "testpassword")
os.environ.setdefault("VELIB_BASIC_USER", "basicuser")
os.environ.setdefault("VELIB_BASIC_PASSWORD", "basicpassword")
os.environ.setdefault("VELIB_API_URL", "https://fake-velib.test/api")
os.environ.setdefault("VELIB_API_BASE_URL", "https://fake-opendata.test")
