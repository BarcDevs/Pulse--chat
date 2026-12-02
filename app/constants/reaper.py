from app.constants.time import MINUTE_IN_SECONDS

# A reply is stored as `streaming` while the model answers (60 s model timeout plus up to 8 s for
# the suggestions). Past this age the process that owned it is gone (deploy, crash, OOM).
STALE_REPLY_SECONDS = 3 * MINUTE_IN_SECONDS
REAP_INTERVAL_SECONDS = MINUTE_IN_SECONDS
