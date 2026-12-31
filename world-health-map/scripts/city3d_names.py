"""3Dの街（実際の建物）に出す名前を選ぶ。build_city3d.py から使う。

段階1: 全体を見ているときに出す場所。種類が偏らないように手で選んだもの（TOP）
段階2: 少し近づくと出る。病院・大使館・駅・寺社や教会・美術館・公園など
段階3: もっと近づくと出る。ビル・ホテル・店など名前のある建物
個人の住まい（マンション・アパート・大使公邸など）の名前は入れない。
"""
import json, math, os, re
from city3d_more import TOP as MORE
from city3d_pick import pick
from city3d_world import WORLD

# 種類: (日本語の説明, 英語の説明)
CHECK = ("診療しているかどうかは、公式の情報で確かめてください。", "Please check official information for current services.")
KIND = {"hospital": ("病院。" + CHECK[0], "Hospital. " + CHECK[1]), "clinic": ("診療所。" + CHECK[0], "Clinic. " + CHECK[1]), "embassy": ("大使館・領事館など", "Diplomatic mission"),
        "station": ("駅", "Station"), "worship": ("寺社・教会など", "Place of worship"), "museum": ("美術館・博物館", "Museum or gallery"), "theatre": ("劇場・ホール", "Theatre or hall"),
        "park": ("公園・庭園", "Park or garden"), "school": ("大学・学校", "University or school"), "library": ("図書館", "Library"), "public": ("役所・公共の建物", "Public building"),
        "sight": ("見どころ", "Sight"), "hotel": ("ホテル", "Hotel"), "building": ("ビル・施設", "Building")}

# (元の名前, 種類, 日本語, 英語, 日本語の説明, 英語の説明[, 高さ m, 緯度, 経度])
TOP = {
    "tokyo": [
        ("東京タワー", "sight", "東京タワー", "Tokyo Tower", "1958年に完成した高さ333メートルの電波塔。", "A 333 m broadcasting tower completed in 1958.", 333, 35.65858, 139.74544),
        ("増上寺", "worship", "増上寺", "Zojo-ji", "徳川将軍家の墓所があるお寺。", "A temple holding the graves of Tokugawa shoguns."),
        ("愛宕神社", "worship", "愛宕神社", "Atago Shrine", "愛宕山の上にある神社。急な石段で知られる。", "A hilltop shrine known for its steep stone steps."),
        ("旧芝離宮恩賜庭園", "park", "旧芝離宮恩賜庭園", "Kyu-Shiba-rikyu Gardens", "江戸時代の大名庭園を受け継ぐ、池のある庭園。", "A pond garden that began as a feudal lord's garden in the Edo period."),
        ("芝公園", "park", "芝公園", "Shiba Park", "1873年に開かれた、日本で最も古い公園の一つ。", "Opened in 1873, one of Japan's oldest public parks."),
        ("サントリーホール", "theatre", "サントリーホール", "Suntory Hall", "1986年に開館したコンサートホール。", "A concert hall opened in 1986."),
        ("大倉集古館", "museum", "大倉集古館", "Okura Museum of Art", "日本や東洋の古美術を集めた美術館。", "A museum of Japanese and other Asian antiquities."),
        ("虎の門病院", "hospital", "虎の門病院", "Toranomon Hospital", None, None),
        ("東京都済生会中央病院", "hospital", "東京都済生会中央病院", "Tokyo Saiseikai Central Hospital", None, None),
        ("新橋", "station", "新橋駅", "Shimbashi Station", "JR・地下鉄・ゆりかもめが集まる駅。", "A hub for JR, subway and Yurikamome lines."),
    ],
    "paris": [
        ("Tour Eiffel", "sight", "エッフェル塔", "Eiffel Tower", "1889年の万国博覧会のために建てられた。高さ330メートル。", "Built for the 1889 World's Fair. 330 m tall.", 330, 48.85826, 2.2945),
        ("Arc de Triomphe", "sight", "凱旋門", "Arc de Triomphe", "1836年に完成。12本の大通りがここから広がる。", "Completed in 1836; twelve avenues radiate from it.", 50, 48.87379, 2.29504),
        ("Palais de Chaillot", "sight", "シャイヨー宮（トロカデロ）", "Palais de Chaillot (Trocadéro)", "1937年の万国博覧会のときに建てられた。エッフェル塔の正面にある。", "Built for the 1937 exposition, facing the Eiffel Tower.", 34, 48.8622, 2.2884),
        ("Grand Palais", "museum", "グラン・パレ", "Grand Palais", "1900年の万国博覧会のために建てられた、ガラス屋根の展示館。", "A glass-roofed exhibition hall built for the 1900 exposition."),
        ("Musée Guimet", "museum", "ギメ東洋美術館", "Guimet Museum", "アジアの美術を集めた国立の美術館。", "The national museum of Asian arts."),
        ("Palais de Tokyo", "museum", "パレ・ド・トーキョー", "Palais de Tokyo", "1937年の万国博覧会のときに建てられた。今は現代美術の展示館。", "Built for the 1937 exposition; now a contemporary art centre."),
        ("Cathédrale américaine de Paris", "worship", "アメリカ大聖堂", "American Cathedral in Paris", "19世紀に建てられた、とがった塔のある教会。", "A 19th-century church with a tall spire."),
        ("Théâtre des Champs-Elysées", "theatre", "シャンゼリゼ劇場", "Théâtre des Champs-Élysées", "1913年に開場。同じ年に「春の祭典」が初演された。", "Opened in 1913, the year \"The Rite of Spring\" premiered here."),
        ("Clinique Bizet", "hospital", "ビゼ病院（Clinique Bizet）", "Clinique Bizet", None, None),
        ("Champ de Mars", "park", "シャン・ド・マルス公園", "Champ de Mars", "エッフェル塔の足もとに広がる公園。", "The park stretching from the foot of the Eiffel Tower."),
    ],
    "nairobi": [
        ("Embassy of Japan", "embassy", "在ケニア日本国大使館", "Embassy of Japan", "日本の大使館。行くときは、公式サイトで場所と受付時間を確かめてください。", "Check the official website for the address and opening hours before visiting."),
        ("KICC", "sight", "ケニヤッタ国際会議場（KICC）", "KICC", "1973年に完成した、丸い塔が目印の会議場。", "The conference centre completed in 1973, known for its round tower.", 106, -1.28872, 36.82305),
        ("Jamia Mosque", "worship", "ジャミア・モスク", "Jamia Mosque", "街の中心にある、丸屋根と塔のモスク。", "A domed mosque with minarets in the city centre."),
        ("Holy Family Basilica", "worship", "ホーリー・ファミリー大聖堂", "Holy Family Basilica", "カトリックのナイロビ大司教区の聖堂。", "The cathedral church of the Catholic Archdiocese of Nairobi."),
        ("Kenya National Archives", "museum", "ケニア国立公文書館", "Kenya National Archives", "もとは銀行だった建物。公文書のほか、美術品や民具も展示する。", "A former bank building that also displays art and artefacts."),
        ("Uhuru Park", "park", "ウフル公園", "Uhuru Park", "「ウフル」はスワヒリ語で自由という意味。街の中心にある公園。", "The park in the city centre; \"uhuru\" is Swahili for freedom."),
        ("Nairobi Central Railway Station", "station", "ナイロビ中央駅", "Nairobi Central Railway Station", "街の南東にある、古くからの鉄道の駅。", "The city's historic railway station."),
        ("Nairobi Railway Museum", "museum", "ナイロビ鉄道博物館", "Nairobi Railway Museum", "蒸気機関車などを展示する博物館。", "A museum displaying steam locomotives and more."),
        ("Kenya National Theatre", "theatre", "ケニア国立劇場", "Kenya National Theatre", "1952年に開場した劇場。", "A theatre opened in 1952."),
        ("August 7th Memorial Park", "park", "8月7日記念公園", "August 7th Memorial Park", "1998年の米国大使館爆破事件の跡地にある、追悼の公園。", "A memorial on the site of the 1998 US embassy bombing."),
    ],
    "beijing": [
        ('故宫', 'sight', '故宮（紫禁城）', 'Forbidden City', '明と清の皇帝が暮らした宮殿。1420年に完成した。今は博物館。', 'The palace of the Ming and Qing emperors, completed in 1420; now a museum.'),
        ('天安门', 'sight', '天安門', 'Tiananmen Gate', '紫禁城の南にある門。', 'The gate south of the Forbidden City.', 34, 39.90733, 116.39117),
        ('天安门广场', 'sight', '天安門広場', 'Tiananmen Square', '天安門の南に広がる広場。', 'The large square south of Tiananmen Gate.'),
        ('中国国家博物馆', 'museum', '中国国家博物館', 'National Museum of China', '天安門広場の東側にある国立の博物館。', 'The national museum on the east side of Tiananmen Square.'),
        ('太庙', 'worship', '太廟', 'Imperial Ancestral Temple', '皇帝が先祖をまつった建物。', 'Where the emperors honoured their ancestors.'),
        ('王府井天主堂', 'worship', '王府井天主堂（聖ヨセフ教会）', "St. Joseph's Church, Wangfujing", '王府井の通りにあるカトリックの教会。', 'A Catholic church on Wangfujing Street.'),
        ('中山公园', 'park', '中山公園', 'Zhongshan Park', '天安門の西隣にある公園。孫文（孫中山）にちなむ名前。', 'A park next to Tiananmen, named after Sun Yat-sen.'),
        ('首都剧场', 'theatre', '首都劇場', 'Capital Theatre', '王府井の北にある劇場。', 'A theatre north of Wangfujing.'),
        ('北京协和医院', 'hospital', '北京協和医院', 'Peking Union Medical College Hospital', None, None),
        ('王府井', 'station', '王府井駅', 'Wangfujing Station', 'にぎやかな商店街、王府井の地下鉄の駅。', 'The subway station for the Wangfujing shopping street.'),
    ],
    "bangkok": [
        ('พระบรมมหาราชวัง', 'sight', '王宮', 'Grand Palace', '1782年に建てられ始めた、タイの王宮。', 'The royal palace, begun in 1782.'),
        ('วัดพระศรีรัตนศาสดาราม', 'worship', 'ワット・プラケオ（エメラルド寺院）', 'Wat Phra Kaew', 'エメラルド仏をまつる、王宮の中の寺院。', 'The temple of the Emerald Buddha, inside the Grand Palace grounds.'),
        ('วัดพระเชตุพนวิมลมังคลารามราชวรมหาวิหาร', 'worship', 'ワット・ポー', 'Wat Pho', '大きな寝仏で知られる寺院。', 'A temple known for its giant reclining Buddha.'),
        ('วัดอรุณราชวราราม', 'worship', 'ワット・アルン（暁の寺）', 'Wat Arun', 'チャオプラヤー川の西岸に立つ、高い仏塔のある寺院。', 'The temple with tall spires on the west bank of the Chao Phraya.', 67, 13.74372, 100.48893),
        ('วัดสุทัศนเทพวรารามราชวรมหาวิหาร', 'worship', 'ワット・スタット', 'Wat Suthat', '大ブランコの前にある寺院。', 'The temple facing the Giant Swing.'),
        ('พิพิธภัณฑสถานแห่งชาติ พระนคร', 'museum', 'バンコク国立博物館', 'Bangkok National Museum', 'もとは副王の宮殿だった場所にある博物館。', 'A museum in the former palace of the vice king.'),
        ('ศาลาเฉลิมกรุง', 'theatre', 'サーラー・チャルームクルン王立劇場', 'Sala Chalermkrung Royal Theatre', '1933年に開場した劇場。', 'A theatre opened in 1933.'),
        ('สนามหลวง', 'park', 'サナームルアン（王宮前広場）', 'Sanam Luang', '王室の行事にも使われる広場。', 'An open field also used for royal ceremonies.'),
        ('โรงพยาบาลศิริราช', 'hospital', 'シリラート病院', 'Siriraj Hospital', None, None),
        ('สามยอด', 'station', 'サームヨート駅', 'Sam Yot Station', '旧市街の地下鉄の駅。', 'A subway station in the old town.'),
    ],
    "delhi": [
        ('India Gate', 'sight', 'インド門', 'India Gate', '第一次世界大戦などで亡くなった兵士を追悼する門。高さ42メートル。', 'A 42 m memorial arch to soldiers who died in the First World War and other conflicts.', 42, 28.61291, 77.22951),
        ('Jantar Mantar', 'sight', 'ジャンタル・マンタル', 'Jantar Mantar', '18世紀に作られた天体観測の施設。', 'An 18th-century astronomical observatory.'),
        ('National Museum', 'museum', '国立博物館', 'National Museum', 'インドの歴史と美術を集めた国立の博物館。', 'The national museum of Indian history and art.'),
        ('Rajiv Chowk Central Park', 'park', 'セントラル・パーク（コンノート・プレイス）', 'Central Park, Connaught Place', '円い形の商業地区、コンノート・プレイスの真ん中の公園。', 'The park at the centre of the circular Connaught Place.'),
        ('Prachin Hanuman Mandir', 'worship', 'ハヌマーン寺院', 'Hanuman Mandir', 'コンノート・プレイスの近くにあるヒンドゥー教の寺院。', 'A Hindu temple near Connaught Place.'),
        ('Free Church', 'worship', 'フリー・チャーチ', 'Free Church', '街の中心にあるキリスト教の教会。', 'A Christian church in the city centre.'),
        ('Kamani Auditorium', 'theatre', 'カマニ劇場', 'Kamani Auditorium', '音楽や舞踊の公演が行われる劇場。', 'A venue for music and dance.'),
        ('Embassy of Nepal', 'embassy', 'ネパール大使館', 'Embassy of Nepal', 'ネパールの大使館。', 'The diplomatic mission of Nepal.'),
        ('Mandi House', 'station', 'マンディ・ハウス駅', 'Mandi House Station', '劇場が集まる地区の地下鉄の駅。', 'A metro station in the theatre district.'),
        ('National Philatelic Museum', 'museum', '国立郵便切手博物館', 'National Philatelic Museum', '切手を集めた博物館。', 'A museum of postage stamps.'),
    ],
    "singapore": [
        ('Marina Bay Sands', 'hotel', 'マリーナベイ・サンズ', 'Marina Bay Sands', '3つの塔の上に船のような屋上がのる、2010年開業のホテル。', 'A hotel opened in 2010, with a ship-like roof across three towers.', 200, 1.28345, 103.86075),
        ('Merlion Park', 'park', 'マーライオン公園', 'Merlion Park', '頭がライオン、体が魚の像がある公園。', "Home of the statue with a lion's head and a fish's body."),
        ('ArtScience Museum', 'museum', 'アートサイエンス・ミュージアム', 'ArtScience Museum', '蓮の花のような形をした美術館。', 'A museum shaped like a lotus flower.'),
        ('Esplanade Theatres on the Bay', 'theatre', 'エスプラネード劇場', 'Esplanade – Theatres on the Bay', 'とげのある屋根がドリアンに似た劇場。2002年に開場。', 'A venue opened in 2002; its spiky roofs resemble durians.'),
        ('National Gallery Singapore', 'museum', 'ナショナル・ギャラリー・シンガポール', 'National Gallery Singapore', '昔の市庁舎と最高裁判所を使った美術館。', 'An art museum in the former City Hall and Supreme Court.'),
        ("Saint Andrew's Cathedral", 'worship', 'セント・アンドリュース大聖堂', "St Andrew's Cathedral", '白い外壁の英国国教会系の大聖堂。', 'A white Anglican cathedral.'),
        ('Sri Mariamman Temple', 'worship', 'スリ・マリアマン寺院', 'Sri Mariamman Temple', 'シンガポールで最も古いヒンドゥー教の寺院。', "Singapore's oldest Hindu temple."),
        ('Thian Hock Keng', 'worship', '天福宮（シアン・ホッケン寺院）', 'Thian Hock Keng', '航海の女神、媽祖をまつる中国寺院。', 'A Chinese temple to Mazu, goddess of the sea.'),
        ('Asian Civilisations Museum', 'museum', 'アジア文明博物館', 'Asian Civilisations Museum', 'アジア各地の文化と工芸を集めた博物館。', 'A museum of cultures and crafts from across Asia.'),
        ('Raffles Place', 'station', 'ラッフルズ・プレイス駅', 'Raffles Place Station', '高層ビルが並ぶ金融街の駅。', 'The station in the high-rise financial district.'),
    ],
    "london": [
        ('Palace of Westminster', 'sight', 'ウェストミンスター宮殿（国会議事堂）', 'Palace of Westminster', '英国の国会議事堂。', 'The home of the UK Parliament.', 60, 51.4995, -0.1248),
        ('Big Ben', 'sight', 'ビッグ・ベン', 'Big Ben', '高さ96メートルの時計塔。正式な名前はエリザベス・タワー。', 'The 96 m clock tower, officially the Elizabeth Tower.', 96, 51.50073, -0.12462),
        ('Westminster Abbey', 'worship', 'ウェストミンスター寺院', 'Westminster Abbey', '国王の戴冠式が行われる教会。', 'The church where monarchs are crowned.', 69, 51.49937, -0.1275),
        ('London Eye', 'sight', 'ロンドン・アイ', 'London Eye', '2000年に開業した高さ135メートルの観覧車。', 'A 135 m observation wheel opened in 2000.', 135, 51.5033, -0.11954),
        ('National Gallery', 'museum', 'ナショナル・ギャラリー', 'National Gallery', 'トラファルガー広場に面した国立の美術館。', 'The national art museum on Trafalgar Square.'),
        ('Covent Garden Market', 'sight', 'コヴェント・ガーデン', 'Covent Garden', '昔の青果市場を使った商店街。', 'A shopping area in a former fruit and vegetable market.'),
        ("St. James's Park", 'park', 'セント・ジェームズ・パーク', "St James's Park", '池のある王立公園。', 'A royal park with a lake.'),
        ("St Thomas' Hospital", 'hospital', 'セント・トーマス病院', "St Thomas' Hospital", None, None),
        ('London Waterloo', 'station', 'ウォータールー駅', 'London Waterloo', '英国で最も大きな駅の一つ。', "One of Britain's largest railway stations."),
        ('London Coliseum', 'theatre', 'ロンドン・コロシアム', 'London Coliseum', '1904年に開場した劇場。オペラやバレエを上演する。', 'A theatre opened in 1904, staging opera and ballet.'),
    ],
    "rome": [
        ('Colosseo', 'sight', 'コロッセオ', 'Colosseum', '西暦80年ごろに完成した円形闘技場。', 'The amphitheatre completed around AD 80.', 48, 41.89021, 12.49223),
        ('Pantheon', 'sight', 'パンテオン', 'Pantheon', '2世紀に建て直された神殿。大きな円い屋根が残る。', 'A temple rebuilt in the 2nd century, with its great dome intact.', 43, 41.89861, 12.47687),
        ('Fontana di Trevi', 'sight', 'トレヴィの泉', 'Trevi Fountain', '1762年に完成した噴水。', 'The fountain completed in 1762.', 26, 41.90093, 12.48331),
        ('Altare della Patria', 'sight', 'ヴィットリオ・エマヌエーレ2世記念堂', 'Victor Emmanuel II Monument', 'イタリアを統一した王をたたえる白い記念堂。', 'A white monument to the king who united Italy.', 70, 41.8946, 12.4831),
        ('Musei Capitolini', 'museum', 'カピトリーノ美術館', 'Capitoline Museums', 'カンピドーリオの丘にある、古代の彫刻などの美術館。', 'Museums of ancient sculpture and more on the Capitoline Hill.'),
        ('Basilica di Santa Maria Maggiore', 'worship', 'サンタ・マリア・マッジョーレ大聖堂', 'Basilica of Saint Mary Major', 'ローマの四大バシリカの一つ。', "One of Rome's four major basilicas."),
        ('Circo Massimo', 'park', 'チルコ・マッシモ', 'Circus Maximus', '古代の戦車競走の競技場の跡。', 'The site of an ancient chariot-racing stadium.'),
        ('Teatro Argentina', 'theatre', 'アルジェンティーナ劇場', 'Teatro Argentina', '1732年に開場した劇場。', 'A theatre opened in 1732.'),
        ('Fatebenefratelli', 'hospital', 'ファーテベネフラテッリ病院', 'Fatebenefratelli Hospital', None, None),
        ('Colosseo', 'station', 'コロッセオ駅', 'Colosseo Station', 'コロッセオの前の地下鉄の駅。', 'The metro station in front of the Colosseum.'),
    ],
    "newyork": [
        ('Empire State Building', 'sight', 'エンパイア・ステート・ビル', 'Empire State Building', '1931年に完成した、アンテナまでの高さ443メートルのビル。', 'Completed in 1931; 443 m to the tip of its antenna.', 443, 40.74844, -73.98566),
        ('Chrysler Building', 'sight', 'クライスラー・ビル', 'Chrysler Building', '1930年に完成した、高さ319メートルのビル。', 'A 319 m tower completed in 1930.', 319, 40.75165, -73.97536),
        ('Rockefeller Center', 'sight', 'ロックフェラー・センター', 'Rockefeller Center', '1930年代に建てられた、ビルと広場の集まり。', 'A complex of towers and plazas built in the 1930s.', 259, 40.75893, -73.97931),
        ('United Nations Headquarters', 'sight', '国際連合本部', 'United Nations Headquarters', 'イースト川沿いにある国連の本部。', 'The UN headquarters beside the East River.', 155, 40.7489, -73.9681),
        ('Consulate General of Japan', 'embassy', '在ニューヨーク日本国総領事館', 'Consulate General of Japan', '日本の大使館・領事館。行くときは、公式サイトで場所と受付時間を確かめてください。', 'Check the official website for the address and opening hours before visiting.'),
        ('Saint Patrick’s Cathedral', 'worship', 'セント・パトリック大聖堂', "St. Patrick's Cathedral", '1879年に開かれた、カトリックの大聖堂。', 'A Catholic cathedral opened in 1879.'),
        ('MoMA', 'museum', 'ニューヨーク近代美術館（MoMA）', 'MoMA', '近代・現代美術の美術館。', 'The Museum of Modern Art.'),
        ('Stephen A. Schwarzman Building', 'library', 'ニューヨーク公共図書館 本館', 'New York Public Library', '入口のライオン像で知られる図書館。', 'The library known for the lions at its entrance.'),
        ('Bryant Park', 'park', 'ブライアント・パーク', 'Bryant Park', '図書館の裏にある公園。', 'The park behind the public library.'),
        ('Grand Central Terminal', 'station', 'グランド・セントラル駅', 'Grand Central Terminal', '1913年に開業した駅。', 'A railway terminal opened in 1913.'),
    ],
    "saopaulo": [
        ('Museu de Arte de São Paulo', 'museum', 'サンパウロ美術館（MASP）', 'São Paulo Museum of Art (MASP)', '赤い柱で建物を持ち上げた、1968年完成の美術館。', 'The 1968 museum lifted on red beams.'),
        ('Consulado Geral do Japão', 'embassy', '在サンパウロ日本国総領事館', 'Consulate General of Japan', '日本の大使館・領事館。行くときは、公式サイトで場所と受付時間を確かめてください。', 'Check the official website for the address and opening hours before visiting.'),
        ('Parque Trianon', 'park', 'トリアノン公園', 'Trianon Park', 'パウリスタ大通りに残る、森の公園。', 'A patch of forest on Avenida Paulista.'),
        ('Instituto Moreira Salles - IMS Paulista', 'museum', 'モレイラ・サーレス文化研究所', 'Instituto Moreira Salles', '写真などを展示する文化施設。', 'A cultural centre known for photography.'),
        ('Centro Cultural Fiesp', 'theatre', 'FIESP 文化センター', 'Centro Cultural Fiesp', '斜めの外壁が目立つビルの中の文化施設。', 'A cultural centre in a building with a sloping façade.'),
        ('Paróquia São Luís Gonzaga', 'worship', 'サン・ルイス・ゴンザーガ教会', 'São Luís Gonzaga Church', 'パウリスタ大通りにあるカトリックの教会。', 'A Catholic church on Avenida Paulista.'),
        ('Hospital Sírio Libanês', 'hospital', 'シリオ・リバネス病院', 'Hospital Sírio-Libanês', None, None),
        ('Incor', 'hospital', '心臓研究所（InCor）', 'InCor Heart Institute', None, None),
        ('Instituto de Infectologia Emílio Ribas', 'hospital', 'エミリオ・ヒバス感染症研究所', 'Emílio Ribas Institute of Infectology', None, None),
        ('Trianon-Masp', 'station', 'トリアノン・マスピ駅', 'Trianon-Masp Station', '美術館の前の地下鉄の駅。', 'The metro station by the art museum.'),
    ],
    "dubai": [
        ('برج خليفة', 'sight', 'ブルジュ・ハリファ', 'Burj Khalifa', '2010年に開業した、高さ828メートルのビル。', 'The 828 m tower opened in 2010.', 828, 25.19714, 55.27411),
        ('دبي مول', 'sight', 'ドバイ・モール', 'The Dubai Mall', '世界でも最大級の商業施設。', "One of the world's largest shopping malls."),
        ('نافورة دبي', 'sight', 'ドバイ・ファウンテン', 'Dubai Fountain', '人工の湖にある噴水。', 'The fountain on the artificial lake.', 4, 25.1956, 55.275),
        ('دار دبي للأوبرا', 'theatre', 'ドバイ・オペラ', 'Dubai Opera', '船の形をした、2016年開場の劇場。', 'A dhow-shaped theatre opened in 2016.'),
        ('دبي أكواريوم وحديقة الحيوانات المائية', 'museum', 'ドバイ水族館', 'Dubai Aquarium', 'ドバイ・モールの中にある水族館。', 'The aquarium inside The Dubai Mall.'),
        ('برج بارك', 'park', 'ブルジュ・パーク', 'Burj Park', '湖のそばの公園。', 'A park beside the lake.'),
        ('مسجد الغفور', 'worship', 'アル・ガフール・モスク', 'Masjid Al Ghafoor', 'イスラム教の礼拝所。', 'A mosque.'),
        ('Mediclinic', 'hospital', 'メディクリニック', 'Mediclinic', None, None),
        ('دبي مول / برج خليفة', 'station', 'ブルジュ・ハリファ／ドバイ・モール駅', 'Burj Khalifa / Dubai Mall Station', 'ドバイ・メトロの駅。', 'A Dubai Metro station.'),
        ('كوكاكولا أرينا', 'park', 'コカ・コーラ・アリーナ', 'Coca-Cola Arena', '2019年に開場した屋内の催し場。', 'An indoor arena opened in 2019.'),
    ],
    "cairo": [
        ('المتحف المصري', 'museum', 'エジプト考古学博物館', 'Egyptian Museum', '1902年に開館した、古代エジプトの博物館。', 'The museum of ancient Egypt opened in 1902.'),
        ('برج القاهرة', 'sight', 'カイロ・タワー', 'Cairo Tower', '1961年に完成した、高さ187メートルの塔。', 'A 187 m tower completed in 1961.', 187, 30.04592, 31.2243),
        ('ميدان التحرير', 'park', 'タハリール広場', 'Tahrir Square', '街の中心の広場。名前は「解放」という意味。', 'The central square; its name means "liberation".'),
        ('أوبرا القاهرة', 'theatre', 'カイロ・オペラハウス', 'Cairo Opera House', '日本の協力で建てられ、1988年に開場した。', 'Opened in 1988, built with Japanese cooperation.'),
        ('مسجد عمر مكرم', 'worship', 'オマル・マクラム・モスク', 'Omar Makram Mosque', 'タハリール広場のそばのモスク。', 'A mosque beside Tahrir Square.'),
        ('Kasr El Dobara Evangelical Church', 'worship', 'カスル・エル・ドバーラ福音教会', 'Kasr El Dobara Evangelical Church', 'タハリール広場の近くのキリスト教の教会。', 'A Christian church near Tahrir Square.'),
        ('متحف محمود مختار', 'museum', 'マフムード・ムフタール美術館', 'Mahmoud Mukhtar Museum', '彫刻家ムフタールの作品を集めた美術館。', 'A museum of the sculptor Mahmoud Mukhtar.'),
        ('حديقة الأندلس', 'park', 'アンダルス公園', 'Al-Andalus Garden', 'ナイル川の中州にある庭園。', 'A garden on the island in the Nile.'),
        ('مستشفى الانجلو امريكان', 'hospital', 'アングロ・アメリカン病院', 'Anglo-American Hospital', None, None),
        ('السادات', 'station', 'サダト駅', 'Sadat Station', 'タハリール広場の下の地下鉄の駅。', 'The metro station under Tahrir Square.'),
    ],
}
TOP.update(MORE)
# 日本語の呼び名が決まっている場所（段階2・3）
JA = {"Charles de Gaulle-Étoile": "シャルル・ド・ゴール＝エトワール駅", "Charles de Gaulle — Étoile": "シャルル・ド・ゴール＝エトワール駅", "Trocadéro": "トロカデロ駅", "Musée du quai Branly": "ケ・ブランリ美術館", "Maison de la Culture du Japon": "パリ日本文化会館",
      "Musée d'Art Moderne de Paris": "パリ市立近代美術館", "Times Tower": "タイムズタワー", "Teleposta Towers": "テレポスタタワー", "Jeevanjee Gardens": "ジーバンジー・ガーデン", "Central Park": "セントラルパーク", "Nairobi City Hall": "ナイロビ市庁舎", "University of Nairobi - Main Campus": "ナイロビ大学"}

HOME = re.compile(r"マンション|アパート|ハイツ|ハウス|コーポ|レジデン|メゾン|パレス|ハイム|コート|住宅|社宅|寮|宿舎|公邸|邸$|宅$|荘$|仮称|工事|résidence|residence|apartment|\bflats?\b|hostel|condomin|edif[ií]cio residencial", re.I)
OFFICE = re.compile(r"ビル|タワー|センター|会館|ホール|ホテル|プラザ|ヒルズ|庁|局|署|銀行|本社|学校|学園|大学|図書館|郵便|百貨店|building|tower|cent(er|re)|plaza|hall|bank|hotel|house$|mall|office|school|university|library", re.I)
FOREIGN = re.compile(r"[\u0370-\u1cff\u1f00-\u1fff\uac00-\ud7a3]")   # ベトナム語の文字（\u1e00-\u1eff）は読めるので入れない
ODD = re.compile(r"enhancement|hair|aesthetic|cosmetic|wellbeing|sleep|psych|dermat|sex", re.I)   # 旅行者の受診先にならない専門の診療所など
MEDICAL = re.compile(r"clini|health|medic|hospital|dispensary|centre|center|irm|radiolog|クリニック|診療所|病院|医院|メディカル", re.I)
WORK = {"commercial", "office", "hotel", "retail", "public", "government", "government_office", "civic", "school", "university", "college", "hospital", "train_station", "museum", "church", "cathedral", "chapel", "mosque", "temple", "shrine", "industrial", "warehouse", "transportation", "palace"}


def kind_of(t):
    a, b, tr = t.get("amenity"), t.get("building"), t.get("tourism")
    if t.get("office") == "diplomatic":
        return "embassy", 2
    if a in ("hospital", "clinic"):
        return (a, 2 if a == "hospital" else 3) if a == "hospital" or MEDICAL.search(t["name"]) else None
    if t.get("railway") in ("station", "halt"):
        return "station", 2
    if tr in ("museum", "gallery", "aquarium"):
        return "museum", 2 if tr != "gallery" else 3
    if a in ("theatre", "arts_centre"):
        return "theatre", 2
    if a in ("university", "college", "library"):
        return ("library" if a == "library" else "school"), 2 if "wikidata" in t else 3
    if a == "townhall":
        return "public", 2
    if a == "place_of_worship" or b in ("church", "cathedral", "chapel", "mosque", "temple", "shrine"):
        return "worship", 2 if "wikidata" in t else 3
    if t.get("leisure") in ("park", "garden", "stadium"):
        return "park", 2 if "wikidata" in t else 3
    if tr == "attraction" and "wikidata" in t:
        return "sight", 2
    if b and b not in ("apartments", "residential", "house", "detached", "terrace", "dormitory", "construction", "roof", "boat", "service", "shed", "no"):
        if tr == "hotel" or b == "hotel":
            return "hotel", 3
        if b in WORK or OFFICE.search(t["name"]):
            return ("public" if b in ("public", "government", "government_office", "civic") else "building"), 3
    return None


def mission(city):
    """その都市の日本の公館の名前（missions.json）"""
    here = os.path.dirname(os.path.abspath(__file__))
    ms = [(m["ja"], m["en"]) for m in json.load(open(os.path.join(here, "..", "data", "missions.json")))["missions"] if m["city_en"] == WORLD[city]["key"]]
    return ms[0] if ms else ("日本の在外公館", "Diplomatic mission of Japan")


def names(city, src, buildings, lat0, lon0, limit, inside):
    """buildings: [{"o": 外形, "top": 高さ, "c": 中心}]。返すのは見出しに入れる名前の一覧"""
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    xy = lambda la, lo: ((lo - lon0) * kx, -(la - lat0) * ky)
    here = os.path.dirname(os.path.abspath(__file__))
    land = {c["a2"]: (c["ja"], c["en"]) for c in json.load(open(os.path.join(here, "..", "data", "countries.json")))}
    cells = {}
    for b in buildings:
        xs, zs = [p[0] for p in b["o"]], [p[1] for p in b["o"]]
        for i in range(int(min(xs) // 50), int(max(xs) // 50) + 1):
            for j in range(int(min(zs) // 50), int(max(zs) // 50) + 1):
                cells.setdefault((i, j), []).append(b)

    def at(x, z):
        return [b for b in cells.get((int(x // 50), int(z // 50)), []) if inside((x, z), b["o"])]

    def height(x, z):
        return max((b["top"] for b in at(x, z)), default=3)

    got = []   # (t, x, z)
    for f, whole in ((city + "_poi.json", False), (city + ".json", True)):
        for e in json.load(open(os.path.join(src, f)))["elements"]:
            t = e.get("tags", {})
            if not t.get("name") or (whole and "building" not in t):
                continue
            if whole:
                g = [p for p in (e.get("geometry") or [p for m in e.get("members", []) for p in (m.get("geometry") or [])]) if p]
                if not g:
                    continue
                la, lo = [(min(p[k] for p in g) + max(p[k] for p in g)) / 2 for k in ("lat", "lon")]
            else:
                p = e.get("center") or e
                la, lo = p["lat"], p["lon"]
            x, z = xy(la, lo)
            if math.hypot(x, z) < limit:
                got.append((t, x, z))
    out, used = [], []   # used: (名前, x, z)
    same = lambda a: re.sub(r"[\s・　]|駅$", "", a).lower()

    def add(x, z, h, tier, kind, ja, en, dja, den):
        out.append([round(x), round(z), round(h), tier, kind, ja, "" if en == ja else en] + ([dja, den] if dja else []))
        used.append((same(ja), x, z))
        used.append((same(en), x, z))

    if city in WORLD:   # 手で選んでいない都市は、Wikidata から選ぶ
        osm = {}
        for t, x, z in got:
            if "wikidata" in t:
                osm.setdefault(t["wikidata"], (x, z))
        for q, kind, ja, en, dja, den, x, z in pick(city, src, osm, xy, limit):
            add(x, z, height(x, z), 1, kind, ja, en, dja or (KIND[kind][0] if den else None), den or (KIND[kind][1] if dja else None))
            used.extend((same(t["name"]), u, v) for t, u, v in got if t.get("wikidata") == q)
        for t, x, z in got:   # 日本の大使館・総領事館など
            if t.get("office") == "diplomatic" and t.get("country") == "JP" and not re.search("residence|公邸|cultur|文化|information|JICA|JETRO", t["name"] + t.get("name:en", ""), re.I):
                add(x, z, height(x, z), 1, "embassy", *mission(city), "日本の在外公館。開いている時間や窓口は、公式の情報で確かめてください。", "Japanese diplomatic mission. Please check official information for opening hours.")
                used.append((same(t["name"]), x, z))
                break
    for raw, kind, ja, en, dja, den, *fix in TOP.get(city, []):
        if fix:
            h, (x, z) = fix[0], xy(fix[1], fix[2])
        else:
            c = [(x, z) for t, x, z in got if t["name"] == raw and (kind_of(t) or [kind])[0] == kind]
            if not c:
                print(f"  {city}: 「{raw}」が見つかりません")
                continue
            x, z = c[0]
            h = height(x, z)
        add(x, z, h, 1, kind, ja, en, dja, den)
        used.append((same(raw), x, z))
    if city == "nairobi":
        used += [(same(a), 180, 130) for a in ("Kenyatta International Convention Centre", "KICC Amphitheater")]
    found = []
    for t, x, z in got:
        k = kind_of(t)
        if not k or ODD.search(t["name"]) or HOME.search(t["name"]) or len(t["name"]) >= 45:
            continue
        tier, kind = k[1], k[0]
        if kind == "worship" and re.search("稲荷|大明神", t["name"]):
            tier = 3
        if kind == "building":
            if re.search("hospital|hôpital|病院", t["name"], re.I):   # 昔の病院の名前が建物に残っていることがある
                continue
            big = at(x, z)
            tall = max((b["top"] for b in big), default=0)
            if t["building"] == "yes" and tall < 28 and max((b["a"] for b in big), default=0) < 450:   # 小さな雑居ビル（名字だけの名前が多い）は出さない
                continue
            if tall >= 180:
                tier = 2
        found.append((tier, kind, t, x, z))
    hosp = [f[2]["name"] for f in found if f[1] == "hospital"] + [x[0] for x in TOP.get(city, []) if x[1] == "hospital"]
    found = [f for f in found if not (f[1] == "hospital" and any(f[2]["name"] != h and f[2]["name"] in h for h in hosp))]
    found.sort(key=lambda f: (f[0], "wikidata" not in f[2]))
    for tier, kind, t, x, z in found:
        n = re.sub(r"\s*;\s*", "・", t["name"].strip(" ,"))
        ja = t.get("name:ja") or JA.get(n) or n
        en = t.get("name:en") or n
        if city == "hongkong" and "name:ja" not in t:   # 「中環 Central」のように2つ並ぶ名前は、漢字の方を使う
            ja = re.sub(r"\s+[A-Za-z(].*$", "", ja) or ja
        if FOREIGN.search(ja):   # 読めない文字（アラビア文字・タイ文字など）は英語の名前で出す。無ければ出さない
            ja = en
        if FOREIGN.search(ja) or FOREIGN.search(en):
            continue
        dja = den = None
        c = land.get(t.get("country"))
        if kind == "embassy" and c and city != "tokyo" and re.match(r"(Ambassade|Embassy|High Commission|British High|.*\b(Embassy|High Commission)$)", n):
            ja = c[0] + ("高等弁務官事務所" if "High Commission" in n else "大使館")
        elif kind == "embassy" and c and city != "tokyo" and not re.search(r"Santa Sede|Holy See|Cult?ural|Ufficio|/", n + en):
            if re.search(r"Permanent Mission", en):
                ja, tier = c[0] + "国連代表部", 3
            elif re.search(r"Consul(ate|ado|ato)[ -]*Gen?e?ral|Consolato Generale|Consulado Geral", n + " " + en, re.I):
                ja = c[0] + "総領事館"
            elif re.search(r"Ambasciata|Embaixada|Embassy", n + " " + en):
                ja = c[0] + "大使館"
        if kind == "station" and re.search(r"[ぁ-んァ-ヶ一-龠]", ja) and not ja.endswith("駅"):
            ja += "駅"
        near = 350 if kind in ("station", "park") else 9999 if kind == "embassy" else 400 if kind == "sight" else 120
        if any(a in (same(ja), same(n), same(en)) and math.hypot(u - x, v - z) < near for a, u, v in used):
            continue
        h = height(x, z)
        if not dja and h >= 100 and kind in ("building", "hotel", "public"):
            dja, den = f"高さ約{round(h)}メートル（地図データの登録または推定）。", f"About {round(h)} m tall (recorded or estimated in the map data)."
        add(x, z, h, tier, kind, ja, en, dja, den)
        used.append((same(n), x, z))
    for o in out:   # 個人の診療所は、近づいたときだけ
        if city in WORLD and o[3] < 3 and re.search(r"clinic dr\b|\bdr\b.*clinic", o[5] + " " + o[6], re.I):
            o[3] = 3
    if city in WORLD:   # 名所が少ない都市は、段階2の場所を種類が偏らないように引き上げる
        kinds = [o[4] for o in out if o[3] == 1]
        for most in (1, 2):
            for o in out:
                if len(kinds) < 7 and o[3] == 2 and o[4] not in ("embassy", "clinic", "building") and kinds.count(o[4]) < most and all(math.hypot(o[0] - q[0], o[1] - q[1]) > 120 for q in out if q[3] == 1):
                    o[3] = 1
                    kinds.append(o[4])
    n = [sum(o[3] == k for o in out) for k in (1, 2, 3)]
    print(f"  名前: 段階1 {n[0]}・段階2 {n[1]}・段階3 {n[2]}")
    return out
