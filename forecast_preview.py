"""Dataloka Jakarta BMKG weather forecast: draft only, no publish."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from hashlib import sha256
from html import escape
from io import BytesIO
import argparse, json, math, re, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

TZ=ZoneInfo("Asia/Jakarta")
API="https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4="
AREAS=[
    ("Jakarta Pusat","Gambir","31.71.01.1001"),
    ("Jakarta Utara","Penjaringan","31.72.01.1001"),
    ("Jakarta Barat","Cengkareng Barat","31.73.01.1001"),
    ("Jakarta Selatan","Tebet Timur","31.74.01.1001"),
    ("Jakarta Timur","Utan Kayu Utara","31.75.01.1002"),
]

# One sample kelurahan per named kecamatan (not a complete city forecast).
CITY_AREAS={
    "Jakarta":AREAS,
    "Bandung":[("Sumur Bandung","Braga","32.73.19.1001"),("Cibeunying Kaler","Cigadung","32.73.18.1004"),("Bandung Kulon","Cijerah","32.73.15.1001"),("Bojongloa Kidul","Cibaduyut","32.73.17.1003"),("Antapani","Antapani Kulon","32.73.20.1001")],
    "Surabaya":[("Genteng","Ketabang","35.78.07.1004"),("Semampir","Ampel","35.78.16.1001"),("Tandes","Tandes","35.78.14.1002"),("Wonokromo","Darmo","35.78.04.1005"),("Sukolilo","Keputih","35.78.09.1001")],
    "Semarang":[("Semarang Tengah","Pekunden","33.74.01.1013"),("Semarang Utara","Bandarharjo","33.74.02.1001"),("Semarang Barat","Manyaran","33.74.13.1002"),("Banyumanik","Banyumanik","33.74.11.1005"),("Tembalang","Tembalang","33.74.10.1006")],
    "Medan":[("Medan Barat","Kesawan","12.71.05.1001"),("Medan Belawan","Belawan I","12.71.08.1001"),("Medan Sunggal","Sunggal","12.71.02.1003"),("Medan Johor","Gedung Johor","12.71.11.1005"),("Medan Tembung","Tembung","12.71.14.1005")],
    "Makassar":[("Ujung Pandang","Losari","73.71.04.1008"),("Panakkukang","Masale","73.71.09.1007"),("Bontoala","Bontoala","73.71.06.1004"),("Tamalanrea","Tamalanrea","73.71.14.1001"),("Tamalate","Tanjung Merdeka","73.71.10.1010")],
    "Palembang":[("Ilir Barat Satu","Bukit Lama","16.71.04.1001"),("Ilir Timur Dua","Lawang Kidul","16.71.06.1009"),("Bukit Kecil","Talang Semut","16.71.11.1006"),("Gandus","Gandus","16.71.12.1001"),("Alang Alang Lebar","Talang Kelapa","16.71.15.1003")],
    "Yogyakarta":[("Gondokusuman","Kotabaru","34.71.03.1002"),("Danurejan","Suryatmajan","34.71.04.1001"),("Gedongtengen","Sosromenduran","34.71.05.1001"),("Jetis","Bumijo","34.71.02.1001"),("Mergangsan","Keparakan","34.71.12.1001")],
    "Bekasi":[("Bekasi Timur","Margahayu","32.75.01.1002"),("Bekasi Barat","Kranji","32.75.02.1002"),("Bekasi Utara","Perwira","32.75.03.1002"),("Bekasi Selatan","Pekayonjaya","32.75.04.1001"),("Pondokgede","Jatiwaringin","32.75.08.1001")],
    "Depok":[("Pancoran Mas","Depok Jaya","32.76.01.1007"),("Cimanggis","Harjamukti","32.76.02.1007"),("Sawangan","Pasir Putih","32.76.03.1001"),("Sukmajaya","Abadijaya","32.76.05.1003"),("Beji","Beji","32.76.06.1001")],
    "Bogor":[("Bogor Selatan","Batu Tulis","32.71.01.1001"),("Bogor Timur","Baranangsiang","32.71.02.1002"),("Bogor Tengah","Paledang","32.71.03.1002"),("Bogor Barat","Menteng","32.71.04.1001"),("Bogor Utara","Bantarjati","32.71.05.1001")],
    "Tangerang":[("Tangerang","Sukarasa","36.71.01.1001"),("Batuceper","Batuceper","36.71.03.1001"),("Cipondoh","Cipondoh","36.71.05.1001"),("Karawaci","Karawaci","36.71.07.1001"),("Neglasari","Neglasari","36.71.10.1001")],
    "Denpasar":[("Denpasar Selatan","Serangan","51.71.01.1001"),("Denpasar Selatan","Sesetan","51.71.01.1003"),("Denpasar Timur","Kesiman","51.71.02.1003"),("Denpasar Barat","Dauh Puri","51.71.03.1005"),("Denpasar Utara","Tonja","51.71.04.1004")],
    "Balikpapan":[("Balikpapan Timur","Manggar","64.71.01.1001"),("Balikpapan Barat","Baru Ilir","64.71.02.1001"),("Balikpapan Utara","Batu Ampar","64.71.03.1001"),("Balikpapan Selatan","Sepinggan","64.71.05.1002"),("Balikpapan Kota","Prapatan","64.71.06.1001")],
    "Malang":[("Blimbing","Arjosari","35.73.01.1002"),("Klojen","Klojen","35.73.02.1001"),("Kedungkandang","Mergosono","35.73.03.1002"),("Sukun","Ciptomulyo","35.73.04.1001"),("Lowokwaru","Dinoyo","35.73.05.1004")],
    "Batam":[("Batam Kota","Teluk Tering","21.71.10.1003"),("Batu Aji","Tanjung Uncang","21.71.12.1001"),("Lubuk Baja","Kampung Pelita","21.71.06.1001"),("Nongsa","Batu Besar","21.71.04.1002"),("Sekupang","Sungai Harapan","21.71.03.1001")],
    "Pekanbaru":[("Bukit Raya","Simpang Tiga","14.71.07.1005"),("Marpoyan Damai","Tangkerang Barat","14.71.09.1001"),("Pekanbaru Kota","Tanah Datar","14.71.02.1003"),("Sukajadi","Jadirejo","14.71.01.1002"),("Tenayan Raya","Rejosari","14.71.10.1004")],
    "Tangerang Selatan":[("Ciputat","Ciputat","36.74.04.1003"),("Pamulang","Pondok Benda","36.74.06.1003"),("Pondok Aren","Pondok Aren","36.74.03.1005"),("Serpong","Ciater","36.74.01.1001"),("Serpong Utara","Pondok Jagung","36.74.02.1004")],
    "Bandar Lampung":[("Kedaton","Kedaton","18.71.01.1003"),("Kemiling","Kemiling Permai","18.71.13.1004"),("Panjang","Panjang Selatan","18.71.04.1001"),("Rajabasa","Rajabasa","18.71.10.1001"),("Sukarame","Sukarame","18.71.02.1003")],
    "Samarinda":[("Samarinda Kota","Pasar Pagi","64.72.09.1003"),("Samarinda Seberang","Sungai Keledang","64.72.02.1001"),("Samarinda Ulu","Air Hitam","64.72.03.1006"),("Samarinda Utara","Lempake","64.72.05.1003"),("Sungai Kunjang","Loa Bakung","64.72.06.1001")],
    "Surakarta":[("Laweyan","Laweyan","33.72.01.1002"),("Serengan","Serengan","33.72.02.1003"),("Pasar Kliwon","Kauman","33.72.03.1009"),("Jebres","Jebres","33.72.04.1010"),("Banjarsari","Manahan","33.72.05.1011")],
    "Padang":[("Padang Selatan","Belakang Pondok","13.71.01.1001"),("Padang Timur","Sawahan","13.71.02.1001"),("Padang Barat","Purus","13.71.03.1004"),("Padang Utara","Air Tawar Barat","13.71.04.1002"),("Bungus Teluk Kabung","Bungus Barat","13.71.05.1002")],
    "Pontianak":[("Pontianak Selatan","Benua Melayu Laut","61.71.01.1002"),("Pontianak Timur","Parit Mayor","61.71.02.1001"),("Pontianak Barat","Sungai Jawi Dalam","61.71.03.1002"),("Pontianak Utara","Siantan Hulu","61.71.04.1001"),("Pontianak Kota","Mariana","61.71.05.1004")],
    "Banjarmasin":[("Banjarmasin Selatan","Mantuil","63.71.01.1001"),("Banjarmasin Timur","Kuripan","63.71.02.1001"),("Banjarmasin Barat","Belitung Utara","63.71.03.1001"),("Banjarmasin Utara","Alalak Tengah","63.71.04.1001"),("Banjarmasin Tengah","Mawar","63.71.05.1003")],
    "Manado":[("Wenang","Wenang Selatan","71.71.04.1006"),("Wanea","Wanea","71.71.07.1001"),("Sario","Ranotana","71.71.06.1007"),("Malalayang","Bahu","71.71.09.1002"),("Mapanget","Paniki Bawah","71.71.08.1001")],
    "Banda Aceh":[("Baiturrahman","Kampung Baru","11.71.01.2001"),("Kuta Alam","Mulia","11.71.02.2001"),("Meuraxa","Punge Jurong","11.71.03.2001"),("Syiah Kuala","Jeulingke","11.71.04.2001"),("Lueng Bata","Lueng Bata","11.71.05.2001")],
    "Jambi":[("Jambi Selatan","Pasir Putih","15.71.02.1002"),("Jambi Timur","Sijenjang","15.71.03.1001"),("Pasar Jambi","Beringin","15.71.04.1001"),("Kota Baru","Suka Karya","15.71.07.1001"),("Jelutung","Talang Jauh","15.71.08.1001")],
    "Mataram":[("Ampenan","Ampenan Selatan","52.71.01.1004"),("Mataram","Pagesangan","52.71.02.1001"),("Cakranegara","Cakranegara Selatan","52.71.03.1004"),("Sekarbela","Karang Pule","52.71.04.1001"),("Selaprang","Mataram Barat","52.71.05.1001")],
    "Kupang":[("Alak","Namosain","53.71.01.1001"),("Maulafa","Oepura","53.71.02.1001"),("Kelapa Lima","Kelapa Lima","53.71.03.1001"),("Oebobo","Oebobo","53.71.04.1001"),("Kota Raja","Bakunase","53.71.05.1001")],
    "Jayapura":[("Jayapura Utara","Gurabesi","91.71.01.1001"),("Jayapura Selatan","Argapura","91.71.02.1001"),("Abepura","Asano","91.71.03.1002"),("Muara Tami","Koya Barat","91.71.04.1004"),("Heram","Hedam","91.71.05.1001")],
    "Cirebon":[("Kejaksan","Kejaksan","32.74.01.1001"),("Lemahwungkuk","Pegambiran","32.74.02.1001"),("Harjamukti","Kalijaga","32.74.03.1001"),("Pekalipan","Pekalipan","32.74.04.1002"),("Kesambi","Kesambi","32.74.05.1003")],
    "Kediri":[("Mojoroto","Bandar Lor","35.71.01.1001"),("Mojoroto","Mojoroto","35.71.01.1011"),("Kota","Balowerti","35.71.02.1002"),("Kota","Ngronggo","35.71.02.1014"),("Pesantren","Pesantren","35.71.03.1013")],
    "Bengkulu":[("Selebar","Pagar Dewa","17.71.01.1001"),("Gading Cempaka","Padang Harapan","17.71.02.1001"),("Teluk Segara","Berkas","17.71.03.1001"),("Ratu Agung","Kebun Tebeng","17.71.06.1001"),("Ratu Samban","Padang Jati","17.71.07.1001")],
    "Palangka Raya":[("Pahandut","Pahandut","62.71.01.1001"),("Bukit Batu","Tangkiling","62.71.02.1004"),("Jekan Raya","Palangka","62.71.03.1001"),("Sabangau","Kalampangan","62.71.04.1002"),("Rakumpit","Petuk Bukit","62.71.05.1001")],
    "Kendari":[("Mandonga","Mandonga","74.71.01.1005"),("Kendari","Kandai","74.71.02.1009"),("Baruga","Baruga","74.71.03.1001"),("Poasia","Andonohu","74.71.04.1003"),("Kendari Barat","Kemaraya","74.71.05.1001")],
    "Serang":[("Serang","Serang","36.73.01.1001"),("Kasemen","Warung Jaud","36.73.02.1004"),("Walantaka","Walantaka","36.73.03.1001"),("Curug","Cilaku","36.73.04.1005"),("Cipocok Jaya","Cipocok Jaya","36.73.05.1001")],
    "Tasikmalaya":[("Cihideung","Cilembang","32.78.01.1003"),("Cipedes","Sukamanah","32.78.02.1004"),("Tawang","Cikalang","32.78.03.1004"),("Indihiang","Indihiang","32.78.04.1003"),("Kawalu","Cilamajang","32.78.05.1002")],
    "Madiun":[("Kartoharjo","Klegen","35.77.01.1003"),("Manguharjo","Madiun Lor","35.77.02.1006"),("Manguharjo","Patihan","35.77.02.1003"),("Taman","Kejuron","35.77.03.1006"),("Taman","Taman","35.77.03.1009")],
    "Ambon":[("Nusaniwe","Silale","81.71.01.1013"),("Sirimau","Batu Merah","81.71.02.2003"),("Baguala","Lateri","81.71.03.1018"),("Teluk Ambon","Poka","81.71.04.2002"),("Leitimur Selatan","Hukurila","81.71.05.2001")],
    "Palu":[("Palu Timur","Besusu Barat","72.71.01.1004"),("Palu Barat","Balaroa","72.71.02.1005"),("Palu Selatan","Birobuli Utara","72.71.03.1002"),("Palu Utara","Kayumalue Ngapa","72.71.04.1003"),("Mantikulore","Tondo","72.71.08.1002")],
    "Tanjungpinang":[("Tanjung Pinang Barat","Tanjung Pinang Barat","21.72.01.1001"),("Tanjung Pinang Timur","Melayu Kota Piring","21.72.02.1001"),("Tanjung Pinang Kota","Tanjung Pinang Kota","21.72.03.1001"),("Bukit Bestari","Tanjung Pinang Timur","21.72.04.1001"),("Bukit Bestari","Dompak","21.72.04.1002")],
    "Pangkalpinang":[("Bukit Intan","Air Itam","19.71.01.1007"),("Taman Sari","Opas Indah","19.71.02.1001"),("Pangkal Balam","Pasir Garam","19.71.03.1004"),("Rangkui","Pintu Air","19.71.04.1001"),("Gerunggang","Taman Bunga","19.71.05.1001")],
    "Banjarbaru":[("Landasan Ulin","Syamsudin Noor","63.72.02.1006"),("Cempaka","Palam","63.72.03.1001"),("Banjarbaru Utara","Loktabat Utara","63.72.04.1001"),("Banjarbaru Selatan","Sungai Besar","63.72.05.1001"),("Liang Anggang","Landasan Ulin Barat","63.72.06.1001")],
    "Tanjung Selor":[("Tanjung Selor","Tanjung Selor Hulu","65.01.05.1001"),("Tanjung Selor","Tanjung Selor Hilir","65.01.05.1002"),("Tanjung Selor","Tanjung Selor Timur","65.01.05.1008"),("Tanjung Selor","Jelarai Selor","65.01.05.2003"),("Tanjung Selor","Gunung Seriang","65.01.05.2004")],
    "Gorontalo":[("Kota Barat","Dembe I","75.71.01.1001"),("Kota Selatan","Biawao","75.71.02.1010"),("Kota Utara","Wongkaditi Timur","75.71.03.1004"),("Kota Timur","Ipilo","75.71.05.1005"),("Kota Tengah","Wumialo","75.71.06.1001")],
    "Mamuju":[("Mamuju","Binanga","76.02.01.1002"),("Mamuju","Mamunyu","76.02.01.1003"),("Mamuju","Karema","76.02.01.1012"),("Mamuju","Rimuku","76.02.01.1013"),("Simboro","Simboro","76.02.12.1001")],
    "Sofifi":[("Oba Utara","Sofifi","82.72.02.1003"),("Oba Utara","Guraping","82.72.02.1002"),("Oba Utara","Galala","82.72.02.2011"),("Oba Utara","Bukit Durian","82.72.02.2010"),("Oba Utara","Ake Kolano","82.72.02.2007")],
    "Manokwari":[("Manokwari Barat","Manokwari Barat","92.02.12.1001"),("Manokwari Barat","Sanggeng","92.02.12.1002"),("Manokwari Barat","Wosi","92.02.12.1003"),("Manokwari Barat","Amban","92.02.12.1004"),("Manokwari Timur","Pasir Putih","92.02.13.1001")],
    "Sorong":[("Sorong","Remu Utara","96.71.01.1001"),("Sorong Timur","Klamana","96.71.02.1010"),("Sorong Barat","Klawasi","96.71.03.1005"),("Sorong Utara","Malanu","96.71.05.1002"),("Sorong Manoi","Klaligi","96.71.06.1001")],
    "Nabire":[("Nabire","Kali Bobo","94.01.01.1002"),("Nabire","Girimulyo","94.01.01.1004"),("Nabire","Oyehe","94.01.01.1006"),("Nabire","Karang Mulia","94.01.01.1007"),("Nabire","Siriwini","94.01.01.1009")],
    "Merauke":[("Merauke","Samkai","93.01.01.1002"),("Merauke","Karang Indah","93.01.01.1003"),("Merauke","Mandala","93.01.01.1004"),("Merauke","Maro","93.01.01.1005"),("Merauke","Muli","93.01.01.1013")],
    "Wamena":[("Wamena","Wamena Kota","95.01.01.1001"),("Wamena","Sinapuk","95.01.01.1006"),("Wamena","Sinakma","95.01.01.1007"),("Wamena","Honelama","95.01.01.2002"),("Wamena","Honelama Dua","95.01.01.2008")],
}

# Some provincial seats are not autonomous cities; validate against the actual BMKG municipality.
CAPITAL_JURISDICTIONS={
    "Tanjungpinang": "Kota Tanjung Pinang",
    "Pangkalpinang": "Kota Pangkal Pinang",
    "Banjarbaru": "Kota Banjarbaru",
    "Tanjung Selor": "Kabupaten Bulungan",
    "Gorontalo": "Kota Gorontalo",
    "Mamuju": "Kabupaten Mamuju",
    "Sofifi": "Kota Tidore Kepulauan",
    "Manokwari": "Kabupaten Manokwari",
    "Sorong": "Kota Sorong",
    "Nabire": "Kabupaten Nabire",
    "Merauke": "Kabupaten Merauke",
    "Wamena": "Kabupaten Jayawijaya",
}
CAPITAL_COVERAGE={
    "Tanjung Selor": "Kecamatan Tanjung Selor, Kabupaten Bulungan",
    "Mamuju": "Kecamatan Mamuju dan Simboro, Kabupaten Mamuju",
    "Sofifi": "Sofifi dan sekitarnya di Kecamatan Oba Utara, Kota Tidore Kepulauan",
    "Manokwari": "Distrik Manokwari Barat dan Manokwari Timur, Kabupaten Manokwari",
    "Nabire": "Distrik Nabire, Kabupaten Nabire",
    "Merauke": "Distrik Merauke, Kabupaten Merauke",
    "Wamena": "Distrik Wamena, Kabupaten Jayawijaya",
}

WITA_CITIES={"Makassar","Denpasar","Balikpapan","Samarinda","Banjarmasin","Manado","Mataram","Kupang","Kendari","Palu","Banjarbaru","Tanjung Selor","Gorontalo","Mamuju"}
WIT_CITIES={"Jayapura","Ambon","Sofifi","Manokwari","Sorong","Nabire","Merauke","Wamena"}

def city_tz(city):
    if city in WIT_CITIES: return ZoneInfo("Asia/Jayapura")
    return ZoneInfo("Asia/Makassar") if city in WITA_CITIES else TZ

def city_zone(city):
    if city in WIT_CITIES: return "WIT"
    return "WITA" if city in WITA_CITIES else "WIB"

def area_name(value):
    # Known administrative spelling variants; the ADM4 code must still match.
    value=" ".join(str(value).casefold().replace("-"," ").split())
    value=re.sub(r"\b(?:kecamatan|kemantren|kelurahan|distrik|gampong|desa)\s+","",value)
    aliases={"ilir barat i":"ilir barat satu","ilir timur ii":"ilir timur dua","bukitkecil":"bukit kecil","bukitlama":"bukit lama","talangsemut":"talang semut","lawangkidul":"lawang kidul","talangkelapa":"talang kelapa","alangalang lebar":"alang alang lebar","alangalanglebar":"alang alang lebar"}
    return aliases.get(value,value).replace(" ","")

MONTHS="Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
DAYS="Senin Selasa Rabu Kamis Jumat Sabtu Minggu".split()
OUT=Path("weather-output")

def get_json(url):
    for attempt in range(3):
        try:
            req=Request(url,headers={"Accept":"application/json","User-Agent":"DatalokaWeather/1.0 (https://dataloka.id)"})
            with urlopen(req,timeout=30) as resp:
                return json.loads(resp.read(2_000_000))
        except HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==2:
                raise RuntimeError(f"BMKG HTTP {e.code}") from None
            time.sleep(2**attempt)
    raise RuntimeError("BMKG request failed")

def number(v,low,high):
    if isinstance(v,bool) or v is None: raise ValueError("Invalid numeric value")
    n=float(v)
    if not math.isfinite(n) or not low<=n<=high: raise ValueError("Invalid numeric range")
    return n

def parse(raw,area,now,city_name="Jakarta"):
    city,village,code=area
    tz=city_tz(city_name)
    now=now.astimezone(tz)
    loc=raw["lokasi"]
    area_valid=(city.casefold() in loc["kotkab"].casefold()) if city_name=="Jakarta" else (area_name(city_name) in area_name(loc["kotkab"]) and area_name(city)==area_name(loc.get("kecamatan","")))
    if city_name in CAPITAL_JURISDICTIONS:
        actual = area_name(loc["kotkab"])
        expected = area_name(CAPITAL_JURISDICTIONS[city_name])
        strip_type = lambda x: re.sub(r"^(?:kabupaten|kab\.?|kota)", "", x)
        area_valid = strip_type(actual) == strip_type(expected) and area_name(city) == area_name(loc.get("kecamatan", ""))
    if str(loc["adm4"])!=code or area_name(loc["desa"])!=area_name(village) or not area_valid:
        raise ValueError("BMKG area mismatch: "+code)
    matches=[x for x in raw["data"] if str(x["lokasi"]["adm4"])==code]
    if len(matches)!=1: raise ValueError("BMKG ambiguous location")
    slots={}
    for group in matches[0]["cuaca"]:
        for p in group:
            dt=datetime.fromisoformat(p["local_datetime"]).replace(tzinfo=tz)
            if dt.date()!=now.date(): continue
            utc=datetime.fromisoformat(p["utc_datetime"]).replace(tzinfo=timezone.utc)
            if utc.astimezone(tz)!=dt: raise ValueError("BMKG timezone mismatch")
            issued=datetime.fromisoformat(p["analysis_date"].replace("Z","+00:00"))
            if issued.tzinfo is None: issued=issued.replace(tzinfo=timezone.utc)
            if issued>now+timedelta(minutes=10) or now-issued>timedelta(hours=36): raise ValueError("BMKG forecast stale or future")
            if dt.minute!=0 or dt.second!=0 or dt.microsecond!=0: raise ValueError("BMKG unexpected non-hourly timestamp")
            desc=p["weather_desc"].strip()
            if not desc or len(desc)>100: raise ValueError("BMKG invalid description")
            row={"hour":dt.hour,"desc":desc,"t":number(p["t"],-10,55),"hu":number(p["hu"],0,100),"ws":number(p["ws"],0,250),"issued":issued.isoformat()}
            if dt.hour in slots and slots[dt.hour]!=row: raise ValueError("BMKG conflicting forecast")
            slots[dt.hour]=row
    if not slots or not any(h>=now.hour for h in slots): raise ValueError("BMKG no remaining forecast today: "+code)
    return {"city":city,"village":village,"code":code,"zone":city_zone(city_name),"slots":[slots[h] for h in sorted(slots)]}

def fmt(n):
    return (f"{n:.1f}".rstrip("0").rstrip(".")).replace(".",",")

def date_text(day):
    return f"{DAYS[day.weekday()]}, {day.day} {MONTHS[day.month-1]} {day.year}"

def digest(body): return sha256(body.encode()).hexdigest()

def weather_kind(desc):
    s=desc.casefold()
    if "petir" in s: return "petir"
    if "hujan" in s: return "hujan"
    if "asap" in s: return "asap"
    if "udara kabur" in s: return "udara kabur"
    if "kabut" in s: return "kabut"
    if "berawan" in s: return "berawan"
    if "cerah" in s: return "cerah"
    return "lainnya"

def forecast_theme(data):
    kinds={weather_kind(s["desc"]) for a in data for s in a["slots"]}
    return next(k for k in ("petir","hujan","asap","kabut","udara kabur","berawan","cerah","lainnya") if k in kinds)

def condition_tags(data,city="Jakarta"):
    kinds={weather_kind(s["desc"]) for a in data for s in a["slots"]}
    tags=["Cuaca",city,"BMKG"]
    if kinds & {"petir","hujan"}: tags.append("Hujan")
    for kind in ("petir","asap","kabut","udara kabur","berawan","cerah"):
        if kind in kinds: tags.append(kind.title())
    return tags

def natural_join(items):
    items=list(dict.fromkeys(items))
    return ", ".join(items[:-1])+" dan "+items[-1] if len(items)>1 else (items[0] if items else "")

def weather_icon(desc,hour):
    key=asset_condition(desc)
    if key=="cerah" and (hour<6 or hour>=18): return "🌙"
    if key=="cerah-berawan" and (hour<6 or hour>=18): return "☁️"
    return {"cerah":"☀️","cerah-berawan":"🌤️","berawan":"☁️","berawan-tebal":"☁️","hujan-ringan":"🌦️","hujan-sedang":"🌧️","hujan-deras":"🌧️","hujan-petir":"⛈️","kabut":"🌫️","udara-kabur":"🌫️","asap":"🌫️"}.get(key,"—")

def summary_matrix(data,day,city_name="Jakarta"):
    hours=sorted({s["hour"] for a in data for s in a["slots"]})
    parts=[]
    # Keep the reference's four-column mobile layout even for a full day's hourly data.
    for offset in range(0,len(hours),3):
        chunk=hours[offset:offset+3]
        span=len(chunk)+1
        legend={}
        parts.extend([f'<table aria-label="Ringkasan prakiraan cuaca {escape(city_name)}" style="width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0;border:1px solid #dce5ef;border-radius:14px;overflow:hidden;background:#fff;font-size:12px;margin:0 0 24px;"><thead><tr><th colspan="{span}" style="background:#edf5fc;padding:18px 12px;text-align:left;border:0;color:#132856;"><span style="display:block;font-size:18px;font-weight:700;">Prakiraan Cuaca {escape(city_name)}</span><span style="display:block;font-size:12px;font-weight:400;color:#64748b;">{escape(date_text(day))} · {city_zone(city_name)}</span></th></tr>',
                      '<tr style="background:#132856;color:#ffffff;"><th scope="col" style="width:34%;padding:12px 8px;text-align:left;color:#fff;border:0;">Wilayah</th>'])
        for h in chunk:
            parts.append(f'<th scope="col" style="padding:12px 4px;text-align:center;color:#fff;border:0;">{h:02d}.00</th>')
        parts.append("</tr></thead><tbody>")
        for i,a in enumerate(data):
            bg="#fff" if i%2==0 else "#f6f9fc"
            parts.append(f'<tr style="background:{bg};"><th scope="row" style="padding:14px 8px;text-align:left;border:0;border-bottom:1px solid #e6edf4;font-weight:600;">{escape(a["city"])}<br><small style="color:#64748b;font-weight:400;">{escape(a["village"])}</small></th>')
            rows={s["hour"]:s for s in a["slots"]}
            for h in chunk:
                s=rows.get(h)
                if s is None:
                    parts.append('<td style="text-align:center;" aria-label="Data tidak tersedia">—</td>')
                    continue
                icon=weather_icon(s["desc"],h)
                legend[(icon,s["desc"])]=None
                severe=asset_condition(s["desc"])=="hujan-petir"
                accent="background:#fff0d2;color:#92400e;" if severe else ""
                parts.append(f'<td style="text-align:center;padding:12px 2px;{accent}border:0;border-bottom:1px solid #e6edf4;"><span style="font-size:27px;" role="img" aria-label="{escape(s["desc"],quote=True)}">{icon}</span><br><strong>{fmt(s["t"])}°C</strong></td>')
            parts.append("</tr>")
        legends=" &nbsp; ".join(f"{icon} {escape(desc)}" for icon,desc in legend)
        parts.append(f'<tr><td colspan="{span}" style="padding:12px;background:#f6f9fc;color:#475569;font-size:11px;border:0;border-top:1px solid #e6edf4;line-height:2;">{legends}</td></tr><tr><td colspan="{span}" style="padding:10px 12px;background:#edf5fc;font-size:11px;color:#64748b;border:0;">Sumber: BMKG</td></tr></tbody></table>')
    return "".join(parts)

def village_label(a):
    return "Desa" if a.get("code","").split(".")[-1].startswith("2") else "Kelurahan"

def area_cards(a):
    zone=a.get("zone","WIB")
    parts=[f'<table aria-label="Prakiraan cuaca {escape(a["village"],quote=True)}" style="width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0;border:1px solid #dce5ef;border-radius:14px;overflow:hidden;background:#fff;color:#132856;margin:16px 0 28px;"><thead><tr><th colspan="4" style="padding:16px;background:#edf5fc;text-align:left;border:0;"><span style="font-size:17px;font-weight:700;">📍 {escape(a["city"])}</span><br><small style="font-weight:400;color:#64748b;">{village_label(a)} {escape(a["village"])}</small></th></tr></thead><tbody>']
    for s in a["slots"]:
        severe=asset_condition(s["desc"])=="hujan-petir"
        bg="#fffbeb" if severe else "#fff"
        border="#f3e6bf" if severe else "#e6edf4"
        color="#92400e" if severe else "#132856"
        parts.append(f'<tr style="background:{bg};"><td style="width:19%;padding:16px 4px;text-align:center;border:0;border-bottom:1px solid {border};"><strong style="font-size:14px;">{s["hour"]:02d}.00</strong><br><small style="color:#64748b;">{zone}</small></td><td style="width:16%;text-align:center;font-size:29px;border:0;border-bottom:1px solid {border};"><span role="img" aria-label="{escape(s["desc"],quote=True)}">{weather_icon(s["desc"],s["hour"])}</span></td><td style="width:43%;padding:12px 4px;border:0;border-bottom:1px solid {border};"><strong style="font-size:14px;color:{color};">{escape(s["desc"])}</strong><br><small style="font-size:11px;color:#64748b;">💧 {fmt(s["hu"])}% · 💨 {fmt(s["ws"])} km/jam</small></td><td style="width:22%;text-align:center;font-size:21px;font-weight:700;white-space:nowrap;border:0;border-bottom:1px solid {border};">{fmt(s["t"])}°C</td></tr>')
    parts.append('<tr><td colspan="4" style="padding:10px 12px;background:#f6f9fc;font-size:11px;color:#64748b;border:0;">💧 Kelembapan · 💨 Kecepatan angin</td></tr></tbody></table>')
    return "".join(parts)

def area_narrative(a,i):
    zone=a.get("zone","WIB")
    slots=a["slots"]
    groups=[]
    for s in slots:
        label=s["desc"].lower()
        if groups and groups[-1][0]==label:
            groups[-1][1].append(s["hour"])
        else:
            groups.append((label,[s["hour"]]))
    def timing(hours):
        return "pukul "+natural_join(f"{h:02d}.00" for h in hours)+" "+zone
    first,h=groups[0]
    place=a["village"]
    openings=[f"BMKG memprakirakan {first} di {place} pada {timing(h)}.",f"Cuaca di {place} diprakirakan {first} pada {timing(h)}.",f"{place} diprakirakan mengalami kondisi {first} pada {timing(h)}."]
    result=openings[i%len(openings)]
    for label,hours in groups[1:]:
        result+=f" Pada {timing(hours)}, kondisi cuaca diprakirakan {label}."
    return result

def build(data,now,city_name="Jakarta"):
    if city_name not in CITY_AREAS: raise ValueError("Unsupported city")
    if len(data)!=5: raise ValueError("All five sample areas required")
    now=now.astimezone(city_tz(city_name))
    zone=city_zone(city_name)
    locality="desa" if city_name=="Banda Aceh" else "desa dan kelurahan" if city_name=="Ambon" else "kelurahan"
    if city_name in CAPITAL_JURISDICTIONS:
        labels={village_label(a).lower() for a in data}
        locality=next(iter(labels)) if len(labels)==1 else "desa dan kelurahan"
    day=now.date()
    slug=f"prakiraan-cuaca-{city_name.casefold().replace(' ','-')}-{day.isoformat()}"
    all_slots=[s for a in data for s in a["slots"]]
    ts=[s["t"] for s in all_slots]; hs=[s["hu"] for s in all_slots]; ws=[s["ws"] for s in all_slots]
    theme=forecast_theme(data)
    selected=[(a,s) for a in data for s in a["slots"] if weather_kind(s["desc"])==theme]
    villages=list(dict.fromkeys(a["village"] for a,s in selected))
    locations=natural_join(village_label(a)+" "+a["village"]+", "+a["city"] for a,s in selected)
    hours=sorted({s["hour"] for a,s in selected})
    periods={"dini hari" if h<6 else "pagi hari" if h<11 else "siang hari" if h<15 else "sore hari" if h<18 else "malam hari" for h in hours}
    when=next(iter(periods)) if len(periods)==1 else ""
    label={"petir":"Hujan Petir","hujan":"Hujan","asap":"Asap","udara kabur":"Udara Kabur","kabut":"Kabut","berawan":"Berawan","cerah":"Cerah","lainnya":"Simak Rinciannya"}[theme]
    count={1:"Satu",2:"Dua",3:"Tiga",4:"Empat",5:"Lima"}.get(len(villages),str(len(villages)))
    headline=f"{label} di {count} Wilayah" if theme!="lainnya" else label
    date_short=f"{day.day} {MONTHS[day.month-1]} {day.year}"
    title=f"BMKG: Prakiraan Cuaca {city_name} Hari Ini, {date_short}, {headline}"
    seo_title=f"BMKG: Prakiraan Cuaca {city_name} {date_short}"
    lead=f"Badan Meteorologi, Klimatologi, dan Geofisika (BMKG) merilis prakiraan cuaca {city_name} pada {date_text(day)}."
    timing="pukul "+natural_join(f"{h:02d}.00" for h in hours)+" "+zone if len(hours)<=3 else when
    main_phrase="Hujan disertai petir berpotensi terjadi" if theme=="petir" else f"{label} diprakirakan terjadi"
    lead+=f" {main_phrase}"+(f" pada {timing}" if timing else "")+f" di {locations}." if theme!="lainnya" else f" Berikut rincian prakiraan cuaca di lima {locality} sampel."
    parts=[f"<p><strong>Dataloka.id</strong> - {escape(lead)}</p>"]
    # Describe simultaneous secondary conditions and the final common forecast, only when supported.
    other=[(a,s) for a in data for s in a["slots"] if s["hour"] in hours and weather_kind(s["desc"])!=theme]
    secondary=[]
    for desc in dict.fromkeys(s["desc"] for a,s in other):
        matches=[(a,s) for a,s in other if s["desc"]==desc]
        names=natural_join(a["village"] for a,s in matches)
        hh=sorted({s["hour"] for a,s in matches})
        secondary.append(f"{desc.lower()} diprakirakan terjadi di {names} pada pukul {natural_join(f'{h:02d}.00' for h in hh)} {zone}")
    if secondary:
        text="Sementara itu, "+". ".join(x if i==0 else x[0].upper()+x[1:] for i,x in enumerate(secondary))+"."
        parts.append(f"<p>{escape(text)}</p>")
    latest={a["slots"][-1]["hour"] for a in data}
    last_labels={a["slots"][-1]["desc"].lower() for a in data}
    if len(latest)==1 and len(last_labels)==1 and next(iter(latest))>max(hours):
        parts.append(f"<p>Pada pukul {next(iter(latest)):02d}.00 {zone}, cuaca di lima {locality} tersebut diprakirakan {escape(next(iter(last_labels)))}.</p>")
    parts.extend([f"<p>Suhu udara dalam periode tersebut berkisar {fmt(min(ts))}–{fmt(max(ts))} derajat Celsius dengan kelembapan {fmt(min(hs))}–{fmt(max(hs))}%. Adapun, kecepatan angin berkisar {fmt(min(ws))}–{fmt(max(ws))} km/jam.</p>",(f"<p>Data ini merupakan prakiraan, bukan hasil pengamatan cuaca aktual. Cakupannya meliputi lima {locality} sampel di {CAPITAL_COVERAGE[city_name]}, bukan seluruh wilayah. Kondisi di lokasi lain dapat berbeda.</p>" if city_name in CAPITAL_COVERAGE else "<p>Data ini merupakan prakiraan, bukan hasil pengamatan cuaca aktual. Cakupannya meliputi lima kelurahan, masing-masing satu di setiap kota administrasi Jakarta. Kondisi cuaca di kelurahan lain dapat berbeda. Kepulauan Seribu tidak termasuk dalam data ini.</p>" if city_name=="Jakarta" else f"<p>Data ini merupakan prakiraan, bukan hasil pengamatan cuaca aktual. Cakupannya meliputi lima {locality} sampel di {'empat' if city_name=='Denpasar' else 'tiga' if city_name in ('Kediri','Madiun') else 'empat' if city_name=='Tanjungpinang' else 'lima'} kecamatan Kota {city_name}, bukan seluruh wilayah kota. Kondisi di {locality} lain dapat berbeda.</p>"),f"<h2>Prakiraan Cuaca {city_name} Hari Ini</h2>","<!-- dataloka-weather-protected:start -->",'<div class="dataloka-weather-dashboard dataloka-no-related" style="width:100%;margin:20px 0;color:#132856;">',summary_matrix(data,day,city_name),f"<h2>Rincian Prakiraan Cuaca {city_name} per Wilayah</h2>"])
    for i,a in enumerate(data):
        parts.extend([f"<h3>{i+1}. {escape(a['city'])} – {escape(a['village'])}</h3>",f'<span style="display:block;margin-bottom:14px;">{escape(area_narrative(a,i))}</span>',area_cards(a)])
    parts.extend(["</div>","<!-- dataloka-weather-protected:end -->","<p>Prakiraan cuaca tersebut dapat berubah sewaktu-waktu. Masyarakat yang hendak beraktivitas di luar ruangan disarankan memantau informasi cuaca terbaru serta peringatan dini resmi BMKG untuk wilayah masing-masing. (RK/D-1)</p>","<p><strong>Sumber:</strong> Badan Meteorologi, Klimatologi, dan Geofisika (BMKG).</p>","<p>https://data.bmkg.go.id/prakiraan-cuaca/</p>"])
    body="".join(parts)
    marker=f"<!-- dataloka-weather:{slug}:{digest(body)} -->"
    summary=f"Simak prakiraan cuaca {city_name} hari ini, {date_text(day)}. BMKG memprakirakan {label.lower()} di {natural_join(villages)}." if theme!="lainnya" else f"Simak prakiraan cuaca {city_name} hari ini, {date_text(day)}, berdasarkan data BMKG."
    if len(summary)>155:
        summary=f"Prakiraan cuaca {city_name} hari ini, {date_short}: {label.lower()} di {len(villages)} {locality} sampel, menurut BMKG."
    meta={"_yoast_wpseo_focuskw":f"prakiraan cuaca {city_name} hari ini","_yoast_wpseo_title":seo_title,"_yoast_wpseo_metadesc":summary}
    return {"title":title,"slug":slug,"excerpt":summary,"content":marker+body,"meta":meta,"status":"draft","data":data,"theme":theme,"asset":choose_asset(data),"city":city_name,"tags":condition_tags(data,city_name)}

ASSET_KEYS=("cerah","cerah-berawan","berawan","berawan-tebal","hujan-ringan","hujan-sedang","hujan-deras","hujan-petir","kabut","udara-kabur","asap","cerah-malam","berawan-malam")

def asset_condition(desc):
    label=" ".join(desc.casefold().replace("-"," ").split())
    if "petir" in label: return "hujan-petir"
    if "hujan" in label:
        if any(x in label for x in ("lebat","deras","ekstrem")): return "hujan-deras"
        if "sedang" in label: return "hujan-sedang"
        if "ringan" in label or "lokal" in label: return "hujan-ringan"
        return None
    if "asap" in label: return "asap"
    if "udara kabur" in label: return "udara-kabur"
    if "kabut" in label: return "kabut"
    if "berawan tebal" in label: return "berawan-tebal"
    if "cerah berawan" in label: return "cerah-berawan"
    if "berawan" in label: return "berawan"
    if "cerah" in label: return "cerah"
    return None

def choose_asset(data):
    from collections import Counter
    # Select the most editorially significant actual forecast, not a fabricated condition.
    priority=("hujan-petir","hujan-deras","hujan-sedang","hujan-ringan","asap","kabut","udara-kabur","berawan-tebal","berawan","cerah-berawan","cerah")
    slots=[(asset_condition(s["desc"]),s["hour"]) for a in data for s in a["slots"]]
    available={k for k,h in slots if k}
    if not available: raise ValueError("No matching weather illustration; hold draft")
    chosen=next(k for k in priority if k in available)
    hours=[h for k,h in slots if k==chosen]
    # Day/night follows forecast time, not workflow execution time.
    if chosen in ("cerah","cerah-berawan","berawan","berawan-tebal") and sum(h<6 or h>=18 for h in hours)>len(hours)/2:
        return "cerah-malam" if chosen=="cerah" else "berawan-malam"
    return chosen

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Pratinjau prakiraan dari API BMKG, tanpa publikasi")
    cli.add_argument("--city", choices=list(CITY_AREAS), default="Jakarta")
    args = cli.parse_args()
    now = datetime.now(city_tz(args.city))
    samples = []
    for area in CITY_AREAS[args.city]:
        samples.append(parse(get_json(API + area[2]), area, now, args.city))
        time.sleep(1)
    article = build(samples, now, args.city)
    print(json.dumps({"status": "preview", "city": args.city, "slug": article["slug"], "locations": len(samples)}, ensure_ascii=False))
