"""GET-only inventory and local ruleset preview. No apply or rollback credential."""
import argparse
import json
import subprocess

REPO = "repos/iandorsey00/lemma"
BRANCHES = ["refs/heads/" + name for name in
            ("main", "dev/instances", "release/*", "release/**/*", "integration/*",
             "integration/**/*", "operations", "review/release-governance",
             "feature/release-bootstrap", "fix/rc1-acceptance", "fix/rc1-recovery")]
TAGS = ["refs/tags/v*"]


def preview(app_id):
    if app_id <= 0 or app_id == 15368:
        raise ValueError("Use only the dedicated publisher's numeric GitHub App ID")

    def template(name, target, rules, bypass=None):
        return dict(name="Lemma " + name, target=target, enforcement="disabled",
                    conditions={"ref_name": {"include": BRANCHES if target == "branch" else TAGS,
                                             "exclude": []}},
                    rules=rules, bypass_actors=[bypass] if bypass else [])

    review = dict(required_approving_review_count=0, require_code_owner_review=False,
                  dismiss_stale_reviews_on_push=True, require_last_push_approval=False,
                  required_review_thread_resolution=True, allowed_merge_methods=["merge"])
    checks = dict(strict_required_status_checks_policy=True,
                  required_status_checks=[dict(context=f"test ({os}-latest)", integration_id=15368)
                                          for os in ("ubuntu", "macos")])
    return [
        template("branch integrity", "branch", [
            dict(type="deletion"), dict(type="non_fast_forward"),
            dict(type="pull_request", parameters=review),
            dict(type="required_status_checks", parameters=checks)]),
        template("owner merge", "branch", [dict(type="update")],
                 dict(actor_type="RepositoryRole", actor_id=5, bypass_mode="pull_request")),
        template("immutable versions", "tag", [dict(type="update"), dict(type="deletion")]),
        template("publisher only", "tag", [dict(type="creation")],
                 dict(actor_type="Integration", actor_id=app_id, bypass_mode="always")),
    ]


def read(path):
    result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "GET",
                             REPO + path], capture_output=True, text=True)
    if result.returncode:
        if "HTTP 403" in result.stderr:
            return None
        raise SystemExit(f"Could not inspect {path or 'repository'}. Stop and verify access.")
    return json.loads(result.stdout)


def inventory():
    info = read("")
    if not info or info["id"] != 1519017318 or info["visibility"] != "public":
        raise SystemExit("Unexpected repository or access. Stop.")
    print("Default branch", info["default_branch"], "merge commits", info["allow_merge_commit"])
    changed = info["default_branch"] != "main" or not info["allow_merge_commit"]
    for path in ("/rulesets?includes_parents=true&per_page=100", "/branches?per_page=100",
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
            if path.startswith("/branches?"):
                data = [b["name"] for b in data if b["protected"]]
            elif path.startswith("/rulesets"):
                data = [(r["id"], r["name"], r["enforcement"]) for r in data]
            else:
                data = [r["type"] for r in data]
            print(path, data)
            changed |= bool(data)
    if changed:
        raise SystemExit("Review required. Unknown settings or departure from unprotected baseline.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=int, metavar="PUBLISHER_APP_ID")
    args = parser.parse_args()
    if args.preview is None:
        inventory()
    else:
        print(json.dumps(preview(args.preview), indent=2))
