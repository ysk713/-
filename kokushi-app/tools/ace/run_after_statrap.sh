#!/bin/zsh
# 「ラップで統計」の ACE-Step（statrap-project/tools/ace…）が終わるのを待ってから、国試の伴奏 → ループ → 完成曲 の順に作る。
# ACE-Step を2つ同時に動かすとメモリが足りず両方止まるため。音は鳴らさない（ファイルに書き出すだけ）。
# 実行: zsh kokushi-app/tools/ace/run_after_statrap.sh   記録: kokushi-app/tools/ace/run.log
HERE=${0:A:h}
PY=~/AIworkplace/tools-ext/ACE-Step-1.5/.venv/bin/python
LOG=$HERE/run.log
busy() { pgrep -f "statrap-project/tools/ace" >/dev/null || pgrep -f "ace_all.sh" >/dev/null; }
echo "$(date '+%F %T') 統計の ACE-Step が終わるのを待つ" >> $LOG
quiet=0
while (( quiet < 3 )); do        # 1分おきに見て、3回続けて動いていなければ終わったとみなす（作り直しの合間を除く）
  if busy; then quiet=0; else quiet=$((quiet+1)); fi
  sleep 60
done
echo "$(date '+%F %T') 開始：伴奏" >> $LOG
$PY $HERE/ace_beats.py >> $LOG 2>&1
echo "$(date '+%F %T') 開始：ループの切り出し" >> $LOG
$PY $HERE/ace_loops.py >> $LOG 2>&1
echo "$(date '+%F %T') 開始：完成曲（1分野1曲）" >> $LOG
$PY $HERE/ace_song.py >> $LOG 2>&1
echo "$(date '+%F %T') おわり" >> $LOG
