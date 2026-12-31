"""日本の大使館・総領事館・政府代表部などがある都市（手で作り込んだ都市のほか）。

1行に1都市: id | missions.json の city_en | 中心の緯度 | 経度 | 街の色の型 | 高さの登録がない建物の見積もり（小さい建物の高さ, 広さによる増え方） [| 日本語の名前 | 英語の名前]
中心は、官庁街・旧市街・港など名所が入るところを選んだ。名所の名前は city3d_wiki.py が Wikidata から選ぶ。
"""
import json, os

TABLE = """
abudhabi|Abu Dhabi|24.4870|54.3570|gulf|6,5
kabul|Kabul|34.5200|69.1800|arid|4.5,2.4
tirana|Tirana|41.3275|19.8187|med|7,3.4
yerevan|Yerevan|40.1830|44.5140|tuff|7,3.4
luanda|Luanda|-8.8120|13.2330|africa|5,3.4
canberra|Canberra|-35.3030|149.1300|white|5,2.6
cairns|Cairns|-16.9210|145.7760|tropic|4.5,2.4
perth|City of Perth|-31.9540|115.8590|glass|6,4|パース|Perth
brisbane|Brisbane|-27.4720|153.0240|glass|6,4
melbourne|Melbourne|-37.8160|144.9650|glass|7,4.4
baku|Baku|40.3655|49.8340|sand|7,3.2
sarajevo|Sarajevo|43.8590|18.4270|redroof|6,3
bridgetown|Bridgetown|13.0980|-59.6150|carib|4,2.2
dhaka|Dhaka|23.7330|90.4000|southasia|7,3.4
brussels|Brussels|50.8460|4.3580|brick|11,2.8|ブリュッセル|Brussels
ouagadougou|Ouagadougou|12.3680|-1.5230|earth|3.6,2
sofia|Sofia|42.6960|23.3270|central|9,3
manama|Manama|26.2360|50.5790|gulf|6,4
cotonou|Cotonou|6.3560|2.4250|africa|4,2.2
bandarseribegawan|Bandar Seri Begawan|4.8890|114.9420|tropic|4.5,2.4
lapaz|La Paz|-16.4970|-68.1340|andes|7,3.2
santacruz|Santa Cruz|-17.7830|-63.1820|latin|4.5,2.4|サンタクルス
brasilia|Brasília|-15.7985|-47.8700|white|5,3
curitiba|Curitiba|-25.4300|-49.2700|latin|6,3.6
belem|Belém|-1.4540|-48.5000|latin|5,3
manaus|Manaus|-3.1320|-60.0230|latin|5,2.6
riodejaneiro|Rio de Janeiro|-22.9080|-43.1770|latin|7,4.4
recife|Recife|-8.0630|-34.8760|latin|6,3
gaborone|Gaborone|-24.6550|25.9130|africa|4,2.4
minsk|Minsk|53.9030|27.5600|east|8,3.2
belmopan|Belmopan|17.2500|-88.7690|carib|3.6,1.8
ottawa|Ottawa|45.4240|-75.6970|namerica|7,4
calgary|Calgary|51.0460|-114.0660|namerica|7,5
vancouver|Vancouver|49.2850|-123.1180|glass|8,5
montreal|Montreal|45.5040|-73.5620|namerica|8,4
kinshasa|Kinshasa|-4.3030|15.3100|africa|5,3
bern|Bern|46.9480|7.4460|central|10,2.6
geneva|Geneva|46.2050|6.1480|central|11,2.8
abidjan|Abidjan|5.3220|-4.0190|africa|6,4
santiago|Santiago|-33.4400|-70.6530|latin|8,4
yaounde|Yaoundé|3.8660|11.5170|africa|4.5,2.8
dalian|Dalian|38.9180|121.6390|china|9,4.4
guangzhou|Guangzhou|23.1150|113.3220|china|9,5
shenyang|Shenyang|41.7980|123.4520|china|9,4.2
chongqing|Chongqing|29.5615|106.5790|china|11,5
qingdao|Qingdao|36.0640|120.3190|redroof|7,3.2
bogota|Bogotá|4.6000|-74.0740|andes|6,3.4
sanjose|San José|9.9340|-84.0790|latin|4.5,2.6|サンホセ
havana|Havana|23.1370|-82.3570|carib|7,2.6
nicosia|Nicosia|35.1740|33.3640|sand|5,2.6
prague|Prague|50.0875|14.4130|redroof|11,2.6
dusseldorf|Düsseldorf|51.2250|6.7750|central|11,3
hamburg|Hamburg-Mitte|53.5470|9.9890|brick|12,3|ハンブルク|Hamburg
frankfurt|Frankfurt am Main|50.1110|8.6770|central|12,3.6|フランクフルト|Frankfurt
munich|Munich|48.1390|11.5750|redroof|12,2.6
djibouti|Djibouti|11.5950|43.1480|arid|4,2|ジブチ|Djibouti
copenhagen|Copenhagen|55.6780|12.5800|nordic|12,2.4
santodomingo|Santo Domingo|18.4750|-69.8870|carib|5,2.4|サントドミンゴ|Santo Domingo
algiers|Algiers|36.7780|3.0590|whitemed|9,3
quito|Quito|-0.2200|-78.5120|andes|6,2.6
tallinn|Tallinn|59.4370|24.7450|nordic|8,2.8
asmara|Asmara|15.3370|38.9360|sand|5,2.4
barcelona|Barcelona|41.3940|2.1715|med|14,2.6
laspalmas|Las Palmas de Gran Canaria|28.1020|-15.4160|whitemed|8,2.6|ラスパルマス|Las Palmas
addisababa|Addis Ababa|9.0190|38.7600|africa|4.5,3
helsinki|Helsinki|60.1700|24.9450|nordic|13,2.6
suva|Suva|-18.1430|178.4250|island|4.5,2.2
kolonia|Kolonia|6.9640|158.2080|island|3.6,1.8|コロニア（ポンペイ）|Kolonia (Pohnpei)
strasbourg|Strasbourg|48.5810|7.7480|redroof|11,2.4
marseille|Marseille|43.2940|5.3720|med|11,2.4
lyon|Lyon|45.7620|4.8300|med|14,2.4
libreville|Libreville|0.3900|9.4500|africa|4.5,2.6
edinburgh|City of Edinburgh|55.9500|-3.1910|stone|11,2.6|エディンバラ|Edinburgh
tbilisi|Tbilisi|41.6930|44.8040|med|6,2.8
accra|Accra|5.5480|-0.1980|africa|4,2.6
conakry|Conakry|9.5100|-13.7120|africa|5,2.8
guatemalacity|Guatemala City|14.6400|-90.5130|latin|4.5,2.6
hagatna|Hagatna|13.4750|144.7500|island|4,2.2|ハガッニャ（グアム）|Hagåtña (Guam)
tegucigalpa|Tegucigalpa|14.1050|-87.2050|latin|4.5,2.4
zagreb|Zagreb|45.8120|15.9770|redroof|10,2.6
portauprince|Port-au-Prince|18.5420|-72.3390|carib|4,2.2
budapest|Budapest District XII|47.5000|19.0450|central|13,2.6|ブダペスト|Budapest
surabaya|Surabaya|-7.2520|112.7420|seasia|4.5,2.8
denpasar|Denpasar|-8.6600|115.2230|seasia|4.5,2.2
makassar|Makassar|-5.1360|119.4080|seasia|5,2.6
medan|Medan|3.5850|98.6780|seasia|6,2.6
dublin|Dublin|53.3450|-6.2630|brick|10,2.4
telaviv|Tel Aviv|32.0680|34.7750|whitemed|10,3.4
kolkata|Kolkata|22.5560|88.3480|southasia|8,3
chennai|Chennai|13.0840|80.2830|southasia|6,2.6
bengaluru|Bengaluru|12.9760|77.5960|southasia|6,3
mumbai|Mumbai|18.9310|72.8330|southasia|10,3.4
baghdad|Baghdad|33.3350|44.3950|arid|6,2.4
erbil|Erbil|36.1900|44.0090|arid|4.5,2.2
tehran|Tehran|35.6860|51.4190|arid|8,2.8
reykjavik|Reykjavík|64.1450|-21.9300|iceland|6,2.4
milan|Milan|45.4670|9.1870|med|14,2.6
kingston|Kingston|17.9690|-76.7930|carib|4,2.2
amman|Amman|31.9530|35.9340|limestone|8,2.4
bishkek|Bishkek|42.8760|74.6050|east|5,3
phnompenh|Phnom Penh|11.5690|104.9270|seasia|8,2.6
tarawa|Tarawa|1.3290|172.9780|island|3.4,1.4
jeju|Jeju Province|33.5120|126.5240|korea|6,3|済州|Jeju
busan|Busan|35.1030|129.0340|korea|6,3.4|釜山|Busan
kuwaitcity|Kuwait City|29.3770|47.9840|gulf|7,4.6
astana|Nur-Sultan|51.1280|71.4300|glass|10,5|アスタナ|Astana
vientiane|Vientiane|17.9640|102.6120|seasia|5,2.4
beirut|Beirut|33.8960|35.5040|limestone|12,3.4
colombo|Colombo|6.9310|79.8460|tropic|6,3
vilnius|Vilnius|54.6840|25.2840|redroof|8,2.6
luxembourg|Luxembourg|49.6110|6.1310|central|10,2.6|ルクセンブルク|Luxembourg
riga|Riga|56.9500|24.1090|nordic|11,2.6
tripoli|Tripoli|32.8930|13.1800|whitemed|6,2.6
rabat|Rabat|34.0240|-6.8310|whitemed|6,2.6
chisinau|Chisinau|47.0240|28.8340|east|6,3
antananarivo|Antananarivo|-18.9150|47.5260|highland|6,2.2
majuro|Majuro|7.0930|171.3800|island|3.6,1.6
skopje|Skopje|41.9970|21.4330|med|7,3
bamako|Bamako|12.6420|-7.9990|earth|4,2.2
yangon|Yangon|16.7760|96.1590|seasia|12,2.8
ulaanbaatar|Ulan Bator|47.9180|106.9170|east|8,3.4|ウランバートル|Ulaanbaatar
saipan|Saipan|15.2080|145.7180|island|4,2.4
nouakchott|Nouakchott|18.0870|-15.9750|earth|4,2
valletta|Valletta|35.8980|14.5130|limestone|11,2
portlouis|Port Louis|-20.1620|57.5020|tropic|5,2.8
male|Male|4.1750|73.5090|island|12,3.4
lilongwe|Lilongwe|-13.9600|33.7880|africa|4,2
leon|León de Los Aldama|21.1220|-101.6830|latin|5,2|レオン|León
kotakinabalu|Kota Kinabalu|5.9810|116.0740|tropic|7,3
penang|George Town|5.4180|100.3380|seasia|7,2.4|ジョージタウン（ペナン）|George Town (Penang)
maputo|Maputo|-25.9690|32.5760|africa|7,3
windhoek|Windhoek|-22.5680|17.0850|africa|4.5,2.8
noumea|Nouméa|-22.2740|166.4420|island|5,2.4
abuja|Abuja|9.0600|7.4900|africa|6,3
managua|Managua|12.1560|-86.2720|latin|4,1.8
thehague|The Hague|52.0800|4.3120|brick|9,2.6
oslo|Oslo|59.9120|10.7400|nordic|13,2.8
kathmandu|Kathmandu|27.7060|85.3120|nepal|9,1.8
wellington|Wellington|-41.2850|174.7770|namerica|6,4
auckland|Auckland Region|-36.8490|174.7640|glass|7,4.6|オークランド|Auckland
christchurch|Christchurch|-43.5310|172.6350|white|5,2.4
muscat|Muscat|23.6200|58.5680|whitemed|5,2.2
panama|Panamá|8.9800|-79.5230|glass|7,6|パナマシティ|Panama City
lima|Lima|-12.0470|-77.0310|andes|7,2.4
portmoresby|Port Moresby|-9.4780|147.1500|island|5,3
cebu|Cebu City|10.2950|123.9010|seasia|5,2.4|セブ|Cebu
davao|Davao City|7.0690|125.6100|seasia|5,2.4|ダバオ|Davao
islamabad|Islamabad|33.7270|73.0920|southasia|6,3
karachi|Karachi|24.8510|67.0200|southasia|8,3
warsaw|Warsaw|52.2405|21.0100|central|12,3
lisbon|Lisbon|38.7120|-9.1370|med|12,2
koror|Koror|7.3420|134.4790|island|3.8,1.8
asuncion|Asunción|-25.2820|-57.6350|latin|5,2.8
encarnacion|Encarnación|-27.3330|-55.8660|latin|4.5,2.2
doha|Doha|25.2900|51.5340|gulf|6,3
bucharest|Bucharest|44.4340|26.0940|central|8,3.2
belgrade|Belgrade|44.8180|20.4570|redroof|10,3
vladivostok|Vladivostok|43.1160|131.8850|east|8,3.4
saintpetersburg|Saint Petersburg|59.9380|30.3160|piter|14,2
khabarovsk|Khabarovsk|48.4750|135.0600|east|7,3.2
yuzhnosakhalinsk|Yuzhno-Sakhalinsk|46.9590|142.7350|east|7,3|ユジノサハリンスク
kigali|Kigali|-1.9480|30.0600|africa|4,2.8
riyadh|Riyadh|24.7090|46.6760|gulf|7,3
jeddah|Jeddah|21.4860|39.1880|sand|9,2.6
honiara|Honiara|-9.4310|159.9520|island|4,2.2
victoria|Victoria|-4.6210|55.4530|island|4.5,2.2
khartoum|Khartoum|15.6050|32.5300|arid|6,2.6
stockholm|Stockholm|59.3270|18.0690|nordic|14,2.2
ljubljana|Ljubljana|46.0510|14.5070|redroof|9,2.6
bratislava|Bratislava|48.1440|17.1090|redroof|9,3
dakar|Dakar|14.6690|-17.4340|africa|7,3
juba|Juba|4.8500|31.6000|earth|3.4,1.6
sansalvador|San Salvador|13.6990|-89.1910|latin|4.5,2
chiangmai|Mueang Chiang Mai|18.7880|98.9870|seasia|5,2.4|チェンマイ|Chiang Mai
dushanbe|Dushanbe|38.5750|68.7850|east|6,3
dili|Dili|-8.5560|125.5780|seasia|3.8,2
ashgabat|Ashgabat|37.9400|58.3850|marble|6,3.4
tunis|Tunis|36.7990|10.1780|whitemed|7,2.6
nukualofa|Nuku‘alofa|-21.1370|-175.2010|island|3.6,1.8
ankara|Ankara|39.9320|32.8500|med|10,3
portofspain|Port of Spain|10.6540|-61.5120|carib|4.5,3
daressalaam|Dar es Salaam|-6.8170|39.2880|africa|9,3.4
kyiv|Kyiv|50.4500|30.5200|central|13,2.8|キーウ|Kyiv
kampala|Kampala|0.3160|32.5810|africa|5,3
atlanta|Atlanta|33.7590|-84.3890|namerica|7,5
anchorage|Anchorage|61.2180|-149.8920|namerica|5,3
sanfrancisco|San Francisco|37.7930|-122.4010|namerica|9,5
seattle|Seattle|47.6120|-122.3410|namerica|9,5
chicago|Chicago|41.8840|-87.6280|namerica|12,7
detroit|Detroit|42.3320|-83.0470|namerica|8,5
denver|Denver|39.7430|-104.9900|namerica|7,5
nashville|Nashville|36.1620|-86.7790|namerica|7,4
houston|Houston|29.7590|-95.3660|glass|8,6
honolulu|Honolulu|21.3070|-157.8600|tropic|7,4
boston|Boston|42.3580|-71.0620|namerica|12,3.4
portland|Oregon|45.5190|-122.6770|namerica|9,4|ポートランド|Portland
miami|Miami|25.7740|-80.1900|glass|8,6
losangeles|Los Angeles|34.0530|-118.2460|namerica|8,5
montevideo|Montevideo|-34.9060|-56.2000|latin|8,2.8
tashkent|Tashkent|41.3110|69.2800|east|6,3
caracas|Caracas|10.5050|-66.9130|latin|7,4
danang|Da Nang|16.0680|108.2230|seasia|7,2.8
hochiminh|Ho Chi Minh City|10.7770|106.7000|seasia|9,3|ホーチミン|Ho Chi Minh City
portvila|Port-Vila|-17.7370|168.3150|island|4,2.2
apia|Apia|-13.8310|-171.7650|island|3.8,2
pristina|Pristina|42.6620|21.1640|redroof|7,3.2
sanaa|Sanaa|15.3480|44.2130|earth|9,1.8
pretoria|Pretoria|-25.7450|28.2000|africa|7,3.6
lusaka|Lusaka|-15.4170|28.2850|africa|4.5,2.8
harare|Harare|-17.8290|31.0500|africa|6,3.6
niamey|Niamey|13.5130|2.1120|earth|4,2
portoalegre|Porto Alegre|-30.0310|-51.2300|latin|8,3.6
siemreap|Siem Reap|13.3600|103.8570|seasia|5,2.2
ramallah|Ramallah|31.9040|35.2050|limestone|7,3|ラマッラ|Ramallah|PS
kaohsiung|Kaohsiung|22.6150|120.3010|korea|8,4|高雄|Kaohsiung|TW
"""
HERE = os.path.dirname(os.path.abspath(__file__))
_m = {}
for _x in json.load(open(os.path.join(HERE, "..", "data", "missions.json")))["missions"]:
    _m.setdefault(_x["city_en"], _x)
WORLD = {}
for _l in TABLE.strip().split("\n"):
    _id, _key, _la, _lo, _st, _b, *_n = _l.split("|")
    _x = _m.get(_key) or {"a2": _n[2], "city_ja": _n[0], "city_en": _n[1]}
    WORLD[_id] = {"key": _key, "a2": _x["a2"], "c": (float(_la), float(_lo)), "style": _st, "base": tuple(map(float, _b.split(","))),
                  "ja": _n[0] if _n else _x["city_ja"], "en": _n[1] if len(_n) > 1 else _x["city_en"]}
