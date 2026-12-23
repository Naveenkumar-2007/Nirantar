"""Exercise actual stale Iceberg snapshots without relying on process scheduling."""
from pathlib import Path
from unittest.mock import Mock

import pyarrow as pa
import pytest
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.exceptions import CommitFailedException, CommitStateUnknownException, ValidationException

from nirantar.data.lake import Lake


def _row(tenant: str, value: int) -> pa.Table:
    return pa.table({"tenant_id": [tenant], "value": [value]})


@pytest.fixture
def lake_writers(tmp_path: Path) -> Lake:
    catalog = SqlCatalog("local", uri="sqlite:///:memory:", warehouse=tmp_path.as_posix())
    lake = Lake(catalog)
    lake.append("bronze.events", "ten_one", _row("ten_one", 1))
    return lake


@pytest.mark.parametrize("replace", [False, True])
def test_retry_reloads_other_tenants_commit(lake_writers: Lake, monkeypatch: pytest.MonkeyPatch,
                                           replace: bool) -> None:
    lake = lake_writers
    stale = lake.catalog.load_table("bronze.events")
    lake.append("bronze.events", "ten_two", _row("ten_two", 2))
    monkeypatch.setattr(lake, "_table", Mock(return_value=stale))
    write = lake.replace_tenant if replace else lake.append
    assert write("bronze.events", "ten_one", _row("ten_one", 3)) == 1
    assert sorted(lake.read("bronze.events", "ten_one").value) == ([3] if replace else [1, 3])
    assert list(lake.read("bronze.events", "ten_two").value) == [2]


def test_stale_rebuild_preserves_newer_partition(lake_writers: Lake, monkeypatch: pytest.MonkeyPatch) -> None:
    lake = lake_writers
    stale = lake.catalog.load_table("bronze.events")
    lake.replace_tenant("bronze.events", "ten_one", _row("ten_one", 4))
    monkeypatch.setattr(lake, "_table", Mock(return_value=stale))
    with pytest.raises((CommitFailedException, ValidationException)):
        lake.replace_tenant("bronze.events", "ten_one", _row("ten_one", 3))
    assert list(lake.read("bronze.events", "ten_one").value) == [4]


@pytest.mark.parametrize(("error", "attempts"), [(CommitFailedException, 2), (CommitStateUnknownException, 1)])
def test_commit_retry_limit(lake_writers: Lake, monkeypatch: pytest.MonkeyPatch,
                            error: type[Exception], attempts: int) -> None:
    stale = lake_writers.catalog.load_table("bronze.events")
    lake_writers.append("bronze.events", "ten_two", _row("ten_two", 2))
    monkeypatch.setattr(lake_writers, "_table", Mock(return_value=stale))
    commit = Mock(side_effect=error("commit interrupted"))
    monkeypatch.setattr(type(stale), "append", commit)
    with pytest.raises(error):
        lake_writers.append("bronze.events", "ten_one", _row("ten_one", 3))
    assert commit.call_count == attempts
