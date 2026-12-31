テイク（t*.mp3 と t*.json＝時刻・渡し方）を全部、全行検査して、いちばん崩れの少ないものを選ぶ道具（2026-12-31）。作り直し3曲と新しい160曲で共通。音は鳴らさない。
環境変数：EV_TAKES テイクの場所、EV_SONGS 歌詞のある songs.json、EV_KEY 曲のキー、EV_OLD（あれば）t0＝今の版の歌詞がある songs.json、EV_WORDS 必ず見る言葉（カンマ区切り）
順番：ev_asr.py（whisper）→ ev_sync.py（anaconda）→ ev_mora.py（whisper）→ ev_sum.py（anaconda、sum.json に点と best）
