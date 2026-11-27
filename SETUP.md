# Setup

## 1. Enable the workflow

The workflow at `.github/workflows/update-profile.yml` runs daily and on manual trigger. It uses the built-in `GITHUB_TOKEN`, so no secrets to configure.

After pushing this repo, go to **Actions → Update profile stats → Run workflow** to generate the first set of stats SVGs. Future runs happen automatically at ~04:15 UTC every day.

The workflow needs **contents: write** permission (already declared in the YAML). If you've restricted default permissions for your account, go to **Settings → Actions → General → Workflow permissions** and select **Read and write permissions**.

## 2. Update the "Currently" section

Edit the **Currently** section in `README.md` directly — it's plain Markdown, no generation involved. Update it whenever your focus changes.

## 3. Blog posts

The `generate_stats.py` script fetches your Medium RSS feed (`https://medium.com/feed/@satyamvatsa810`) and updates the list between the `<!-- BLOG-POST-LIST:START -->` and `<!-- BLOG-POST-LIST:END -->` markers in `README.md`. If the feed is unreachable, the existing list is left unchanged.

## 4. Run locally

```bash
pip install requests   # only stdlib is needed, but requests is optional
GITHUB_TOKEN=ghp_... python scripts/generate_stats.py
```

The script writes SVGs into `assets/` and updates `README.md` in place.

## 5. Old workflow cleanup

The old `.github/workflows/snake.yml` has been removed. If the `output` branch still exists, you can delete it:

```bash
git push origin --delete output
```
