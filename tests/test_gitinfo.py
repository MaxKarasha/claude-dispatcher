import pytest

from claude_dispatcher import gitinfo


def make_repo(root, head="ref: refs/heads/main\n", url=None):
    git = root / ".git"
    git.mkdir(parents=True)
    (git / "HEAD").write_text(head)
    cfg = "[core]\n\tbare = false\n"
    if url:
        cfg += f'[remote "origin"]\n\turl = {url}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
    (git / "config").write_text(cfg)
    return root


def test_branch_from_head(tmp_path):
    make_repo(tmp_path, head="ref: refs/heads/feature/push\n", url="git@github.com:acme/shop-api.git")
    assert gitinfo.read(tmp_path) == ("github.com/acme/shop-api", "feature/push")


def test_detached_head_short_sha(tmp_path):
    make_repo(tmp_path, head="0123456789abcdef0123456789abcdef01234567\n")
    assert gitinfo.read(tmp_path) == (None, "0123456")


def test_worktree_gitdir_file(tmp_path):
    main = make_repo(tmp_path / "main", url="https://github.com/acme/shop-api.git")
    wt_git = main / ".git" / "worktrees" / "feat"
    wt_git.mkdir(parents=True)
    (wt_git / "HEAD").write_text("ref: refs/heads/feat-x\n")
    (wt_git / "commondir").write_text("../..\n")
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {wt_git}\n")
    assert gitinfo.read(wt) == ("github.com/acme/shop-api", "feat-x")


@pytest.mark.parametrize(
    "url, expected",
    [
        ("git@github.com:acme/shop-api.git", "github.com/acme/shop-api"),
        ("https://user@gitlab.example.com/team/mobile.git", "gitlab.example.com/team/mobile"),
        ("ssh://git@host:2222/a/b", "host/a/b"),
        ("https://github.com/acme/blog", "github.com/acme/blog"),
    ],
)
def test_normalize_remote(url, expected):
    assert gitinfo.normalize_remote(url) == expected


def test_no_git(tmp_path):
    assert gitinfo.read(tmp_path) == (None, None)
