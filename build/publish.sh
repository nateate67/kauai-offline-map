set -e; R=/home/user/kauai-offline-map
rsync -a --delete --exclude .git --exclude .nojekyll --exclude build ~/k/app/ $R/ 2>/dev/null || { cd $R; find . -mindepth 1 -maxdepth 1 ! -name .git ! -name .nojekyll ! -name build -exec rm -rf {} +; cp -r ~/k/app/. .; }
mkdir -p $R/build; cp ~/k/src/*.py ~/k/src/*.sh ~/k/src/sw.js $R/build/
cd $R; git add -A; git commit -qm "$1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_018piK2ZoJwZBYgZMWx4uScu"; git push origin main 2>&1 | tail -1
