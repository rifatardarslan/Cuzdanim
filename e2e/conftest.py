"""Tarayıcı testlerinin hazırlığı: uygulama geçici bir veritabanıyla gerçekten çalıştırılır, Playwright ona bağlanır.

tests/ klasöründen ayrı durur, çünkü tarayıcı kurulu olmasını gerektirir. Çalıştırma: pytest e2e
"""
import threading

import pytest
from werkzeug.serving import make_server

import db
from app import create_app


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    """Uygulamanın adresi. Playwright page.goto("/kayit") gibi kısa adreslerin başına bunu ekler."""
    app = create_app()
    app.config.update(DATABASE=str(tmp_path_factory.mktemp("e2e") / "test.sqlite"))
    with app.app_context():
        db.init_db()

    sunucu = make_server("127.0.0.1", 0, app, threaded=True)  # 0: boş bir port seç
    is_parcacigi = threading.Thread(target=sunucu.serve_forever, daemon=True)
    is_parcacigi.start()
    yield f"http://127.0.0.1:{sunucu.server_port}"
    sunucu.shutdown()
    is_parcacigi.join()
