"""首次打开工作台，多个接口并发读取同一用户的空档案。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.api.v1.me import _get_or_create_profile
from app.core.db import Base
from app.models.user import User, UserProfile


def test_concurrent_first_profile(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'first.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions.begin() as db:
        db.add(User(id="one", username="one", display_name="One", password_hash="disabled"))
    gate = Barrier(3, timeout=8)

    def open_profile(_):
        with sessions() as db:
            # 每个连接都查到空档案后才允许第一个插入。
            event.listen(db, "before_commit", lambda _: gate.wait(), once=True)
            return _get_or_create_profile(db, "one").user_id

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert list(pool.map(open_profile, range(3))) == ["one"] * 3
    with sessions() as db:
        assert db.query(UserProfile).count() == 1
    engine.dispose()


def test_profile_other_integrity_error_propagates(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'missing.db'}")
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        with pytest.raises(IntegrityError):
            _get_or_create_profile(db, "missing")
    engine.dispose()
