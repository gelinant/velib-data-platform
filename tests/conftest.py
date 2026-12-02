import os

# Set required env vars at collection time, before any module-level reads
# in src/pipeline.py and src/extract/velib.py
os.environ.setdefault("S3_BUCKET_RAW", "RAW")
os.environ.setdefault("VELIB_EMAIL", "test@example.com")
os.environ.setdefault("VELIB_PASSWORD", "testpassword")
os.environ.setdefault("VELIB_BASIC_USER", "basicuser")
os.environ.setdefault("VELIB_BASIC_PASSWORD", "basicpassword")
os.environ.setdefault("VELIB_API_URL", "https://fake-velib.test/api")
os.environ.setdefault("VELIB_API_BASE_URL", "https://fake-opendata.test")
