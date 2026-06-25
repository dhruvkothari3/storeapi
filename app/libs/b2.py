import logging

import b2sdk.v2 as b2

from app.config import config

logger = logging.getLogger(__name__)


def b2_api():
    info = b2.InMemoryAccountInfo()
    api = b2.B2Api(info)
    api.authorize_account("production", config.B2_KEY_ID, config.B2_APPLICATION_KEY)
    return api


def b2_upload_file(local_file: str, file_name: str) -> str:
    """Upload a local file to B2 and return its public download URL."""
    logger.info(f"Uploading {file_name} to B2")
    api = b2_api()
    uploaded = api.get_bucket_by_name(config.B2_BUCKET_NAME).upload_local_file(
        local_file=local_file,
        file_name=file_name,
    )
    download_url = api.get_download_url_for_fileid(uploaded.id_)
    logger.info(f"Uploaded {file_name} to B2, url={download_url}")
    return download_url
