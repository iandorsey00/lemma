"""GET-only inventory and local ruleset preview. No apply or rollback credential."""
import argparse
import json
import subprocess

REPO = "repos/iandorsey00/lemma"
BRANCHES = ["~ALL"]
SCRATCH = ["refs/heads/"+prefix+pattern for prefix in ("work/", "codex/") for pattern in ("*", "**/*")]
TAGS = ["refs/tags/v*"]


def preview():
    def template(name, target, rules, bypass=None, *, all_branches=False):
        return dict(name="Lemma " + name, target=target, enforcement="disabled",
                    conditions={"ref_name": {"include": BRANCHES if target == "branch" else TAGS,
                                             "exclude": SCRATCH if target == "branch" and not all_branches else []}},
                    rules=rules, bypass_actors=[bypass] if bypass else [])

    review = dict(required_approving_review_count=0, require_code_owner_review=False,
                  dismiss_stale_reviews_on_push=True, require_last_push_approval=False,
                  required_review_thread_resolution=True, allowed_merge_methods=["merge"])
    checks = dict(strict_required_status_checks_policy=True,
                  required_status_checks=[dict(context=f"test ({os}-latest)", integration_id=15368)
                                          for os in ("ubuntu", "macos")])
    return [
        template("all branch history", "branch", [
            dict(type="deletion"), dict(type="non_fast_forward")], all_branches=True),
        template("branch integrity", "branch", [
            dict(type="pull_request", parameters=review),
            dict(type="required_status_checks", parameters=checks)]),
        template("owner changes", "branch", [dict(type="creation"), dict(type="update")],
                 dict(actor_type="RepositoryRole", actor_id=5, bypass_mode="always")),
        template("immutable versions", "tag", [dict(type="update"), dict(type="deletion")]),
        template("owner publication", "tag", [dict(type="creation")],
                 dict(actor_type="RepositoryRole", actor_id=5, bypass_mode="always")),
    ]


def read(path):
    result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "GET",
                             REPO + path], capture_output=True, text=True)
    if result.returncode:
        if "HTTP 403" in result.stderr:
            return None
        raise SystemExit(f"Could not inspect {path or 'repository'}. Stop and verify access.")
    return json.loads(result.stdout)


def coverage():
    """Account for every returned ref. Keep live flags separate from proposed scope."""
    seen = set()
    protected = scratch = 0
    page = 1
    while True:
        entries = read(f"/branches?per_page=100&page={page}")
        if not isinstance(entries, list):
            raise SystemExit("Branch enumeration incomplete")
        for branch in entries:
            name = branch["name"]
            if name in seen or type(branch.get("protected")) is not bool:
                raise SystemExit("Unstable or incomplete branch inventory")
            seen.add(name)
            protected += branch["protected"]
            scratch += name.startswith(("work/", "codex/"))
        if len(entries) < 100:
            break
        page += 1
    if not {"main", "dev/instances"} <= seen:
        raise SystemExit("Missing expected branches")
    print("Enumerated", len(seen), "live protected flags", protected,
          "proposed history guard", len(seen), "proposed PR gate", len(seen)-scratch)
    return protected


def inventory():
    info = read("")
    if not info or info["id"] != 1519017318 or info["visibility"] != "public":
        raise SystemExit("Unexpected repository or access. Stop.")
    print("Default branch", info["default_branch"], "merge commits", info["allow_merge_commit"])
    changed = info["default_branch"] != "main" or not info["allow_merge_commit"]
    changed |= bool(coverage())
    for path in ("/rulesets?includes_parents=true&per_page=100",
                 "/rules/branches/main", "/rules/branches/dev%2Finstances",
                 "/actions/permissions", "/actions/permissions/workflow",
                 "/actions/permissions/fork-pr-contributor-approval"):
        data = read(path)
        if data is None:
            print(path, "UNKNOWN — verify in Settings")
            changed = True
        elif path.startswith("/actions/"):
            print(path, {k: v for k, v in data.items() if not k.endswith("_url")})
        else:
            if len(data) >= 100:
                raise SystemExit("Incomplete inventory. Paginate manually before proceeding.")
            if path.startswith("/rulesets"):
                data = [(r["id"], r["name"], r["enforcement"]) for r in data]
            else:
                data = [r["type"] for r in data]
            print(path, data)
            changed |= bool(data)
    if changed:
        raise SystemExit("Review required. Unknown settings or departure from unprotected baseline.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if not args.preview:
        inventory()
    else:
        print(json.dumps(preview(), indent=2))
