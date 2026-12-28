from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings
from app.services.vectorstore import chroma_store


def test_files_uploaded_together_share_one_new_store(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "VECTOR_DB_DIR", str(tmp_path))
    chroma_store._open_vector_store.cache_clear()
    try:
        with ThreadPoolExecutor(8) as pool:
            stores = list(pool.map(lambda _: chroma_store.get_vector_store(), range(8)))
    finally:
        chroma_store._open_vector_store.cache_clear()
    assert all(store is stores[0] for store in stores)
