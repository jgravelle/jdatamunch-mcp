"""`jdatamunch-mcp --version` prints the version and exits 0 (issue #23).

The sibling servers print `<package> <version>`; this one exited 2 because
argparse knew no such flag. The printed version is the same `__version__`
that serverInfo reports.
"""

import pytest

from jdatamunch_mcp import __version__
from jdatamunch_mcp.server import main


@pytest.mark.parametrize("flag", ["--version", "-V"])
def test_version_flag_prints_version_and_exits_zero(flag, capsys):
    with pytest.raises(SystemExit) as exc:
        main([flag])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert out == f"jdatamunch-mcp {__version__}\n"
