"""Dataloka Jakarta BMKG weather forecast: draft only, no publish."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from hashlib import sha256
from html import escape
from io import BytesIO
import argparse, json, math, os, re, sys, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from weather_jakarta.wp_client import WPClient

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

def forecast_slug(city_name,day,*,legacy=False):
    city=city_name.casefold().replace(" ","-")
    suffix="-hari-ini" if not legacy and day.isoformat()>=TITLE_FORMAT_START else ""
    return f"prakiraan-cuaca-{city}{suffix}-{day.isoformat()}"

def find_forecast(wp,city_name,day):
    slug=forecast_slug(city_name,day)
    found=wp.find_slug(slug)
    if found:
        return slug,found
    legacy=forecast_slug(city_name,day,legacy=True)
    if legacy!=slug:
        found=wp.find_slug(legacy)
        if found:
            return legacy,found
    return slug,[]

def outdoor_planning_summary(data, now, zone):
    """Compare mutually available, upcoming BMKG slots in five sample areas."""
    maps = [{s["hour"]: s for s in area["slots"]
             if now.replace(hour=s["hour"], minute=0, second=0, microsecond=0) >= now}
            for area in data]
    hours = sorted(set.intersection(*(set(m) for m in maps))) if len(maps) == 5 else []
    if not hours:
        return ""
    def wet(hour):
        return [a["village"] for a, slots in zip(data, maps)
                if weather_kind(slots[hour]["desc"]) in {"hujan", "petir"}]
    def stamp(hour):
        return f"{hour:02d}.00 {zone}"
    by_hour = {hour: wet(hour) for hour in hours}
    peak = max(hours, key=lambda hour: len(by_hour[hour]))
    names = by_hour[peak]
    heading = "<h2>Jam yang Perlu Diperhatikan untuk Aktivitas Luar</h2>"
    if not names:
        message = (f"Pada {len(hours)} jam prakiraan berikutnya yang tersedia untuk kelima lokasi sampel, "
                   "BMKG tidak mencantumkan hujan atau petir. Ini bukan jaminan kondisi kering di seluruh kota.")
    else:
        message = (f"Di antara jam prakiraan berikutnya yang bisa dibandingkan, pukul {stamp(peak)} "
                   f"termasuk waktu dengan cakupan hujan atau petir terluas: {len(names)} dari 5 lokasi sampel "
                   f"({natural_join(names)}).")
        dry = [h for h in hours if not by_hour[h]]
        if dry:
            shown = ", ".join(f"{h:02d}.00" for h in dry[:3])
            message += (f" Sebagai pembanding, pada pukul {shown} {zone} BMKG tidak mencantumkan "
                        "hujan atau petir di kelima lokasi sampel.")
        else:
            message += " Tidak ada jam pembanding tanpa hujan atau petir di seluruh lokasi sampel."
    return heading + f"<p>{escape(message)}</p>"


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
    slug=forecast_slug(city_name,day)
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
    if day.isoformat()>=TITLE_FORMAT_START:
        title=seo_title=f"Prakiraan Cuaca {city_name} Hari Ini, {date_short}"
    lead=f"Badan Meteorologi, Klimatologi, dan Geofisika (BMKG) merilis prakiraan cuaca {city_name} pada {date_text(day)}."
    timing="pukul "+natural_join(f"{h:02d}.00" for h in hours)+" "+zone if len(hours)<=3 else when
    main_phrase="Hujan disertai petir berpotensi terjadi" if theme=="petir" else f"{label} diprakirakan terjadi"
    lead+=f" {main_phrase}"+(f" pada {timing}" if timing else "")+f" di {locations}." if theme!="lainnya" else f" Berikut rincian prakiraan cuaca di lima {locality} sampel."
    parts=[f"<p><strong>Dataloka.id</strong> - {escape(lead)}</p>"]
    planning = outdoor_planning_summary(data, now, zone)
    if planning:
        parts.append(planning)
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

ASSETS=Path(__file__).resolve().parent/"assets"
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

def cover(article):
    from PIL import Image, ImageOps
    key=article.get("asset") or choose_asset(article["data"])
    if key not in ASSET_KEYS: raise ValueError("Unknown cover asset")
    with Image.open(ASSETS/(key+".png")) as source:
        source=ImageOps.exif_transpose(source).convert("RGB")
        if source.width<1200: raise ValueError("Source illustration below Discover width")
        im=ImageOps.fit(source,(1600,900),method=Image.Resampling.LANCZOS)
    for quality in range(90,39,-5):
        buf=BytesIO(); im.save(buf,format="JPEG",quality=quality,optimize=True,progressive=True)
        if buf.tell()<=500_000: return buf.getvalue()
    raise ValueError("Cover exceeds 500 KB")

def upload(wp,article,jpg):
    key=article["asset"]
    city_name=article.get("city","Jakarta")
    slug="dataloka-cuaca-"+city_name.casefold().replace(" ","-")+"-"+key+"-v2"
    label=key.replace("-"," ")
    alt=f"Ilustrasi cuaca {label} di kawasan perkotaan (gambar generatif, bukan foto kejadian aktual)."
    found=wp.call("GET","media",{"slug":slug,"context":"edit","per_page":5})
    if found:
        if len(found)!=1 or found[0].get("alt_text")!=alt: raise ValueError("Media conflict")
        return int(found[0]["id"])
    req=Request("https://dataloka.id/wp-json/wp/v2/media",data=jpg,method="POST",headers={"Authorization":wp.auth,"Accept":"application/json","User-Agent":"DatalokaEditorialPublisher/1.0","Content-Type":"image/jpeg","Content-Disposition":f'attachment; filename="{slug}.jpg"'})
    with urlopen(req,timeout=45) as r: mid=int(json.loads(r.read(2_000_000))["id"])
    saved=wp.call("POST",f"media/{mid}",payload={"alt_text":alt,"title":"Ilustrasi cuaca "+label,"caption":f"Ilustrasi kondisi cuaca di {city_name}."})
    if saved.get("alt_text")!=alt: raise ValueError("Media alt not verified")
    return mid

def owned(raw,slug):
    match=re.match(r"<!-- dataloka-weather:"+re.escape(slug)+r":([0-9a-f]{64}) -->",raw)
    return bool(match and digest(raw[match.end():])==match.group(1))

def resolve_weather_tags(wp,names):
    ids=[]
    for name in names:
        slug=name.casefold().replace(" ","-")
        terms=wp.call("GET","tags",{"slug":slug,"per_page":5})
        exact=[t for t in terms if t.get("slug")==slug]
        if len(exact)>1: raise ValueError("Duplicate weather tag: "+slug)
        if not exact:
            try:
                exact=[wp.call("POST","tags",payload={"name":name,"slug":slug})]
            except RuntimeError:
                exact=[t for t in wp.call("GET","tags",{"slug":slug,"per_page":5}) if t.get("slug")==slug]
        if len(exact)!=1 or exact[0].get("slug")!=slug or not int(exact[0].get("id") or 0):
            raise ValueError("Weather tag unavailable: "+slug)
        ids.append(int(exact[0]["id"]))
    return ids

def save(wp,article,jpg):
    slug=article["slug"]
    found=wp.find_slug(slug)
    if len(found)>1: raise ValueError("Duplicate slug")
    if found:
        post=wp.get_post(found[0]["id"])
        raw=(post.get("content") or {}).get("raw","")
        if post.get("status")!="draft" or not owned(raw,slug):
            return {"result":"skip-existing-editorial","id":post["id"]}
        if raw==article["content"]: return {"result":"unchanged","id":post["id"]}
        # Protect manually edited title/excerpt/metadata as well; only replace generated body.
        # Leave editor-owned post attributes and cover untouched.
        saved=wp.call("POST",f"posts/{post['id']}",payload={"content":article["content"]})
    else:
        tag_ids=resolve_weather_tags(wp,article["tags"])
        category=wp.category_id("berita")
        mid=upload(wp,article,jpg)
        payload={k:article[k] for k in ("title","slug","excerpt","content","meta","status")}
        payload.update({"categories":[category],"tags":tag_ids,"featured_media":mid})
        saved=wp.call("POST","posts",payload=payload)
    confirmed=wp.get_post(saved["id"])
    if confirmed.get("status")!="draft": raise ValueError("Draft status not confirmed")
    return {"result":"draft-updated" if found else "draft-created","id":confirmed["id"],"slug":slug,"yoast_verified":all((confirmed.get("meta") or {}).get(k)==v for k,v in article["meta"].items()),"featured_image_verified":bool(confirmed.get("featured_media"))}

LIVE_START="2026-11-29"
TITLE_FORMAT_START="2026-12-10"
LIVE_META_KEYS=("_yoast_wpseo_focuskw","_yoast_wpseo_title","_yoast_wpseo_metadesc")

def canonical_html(raw):
    # WordPress can reserialize HTML without changing its structure or content.
    # Keep every tag, attribute (including style), text and comment. Do not
    # accept removed markup, changed data, or a missing ownership marker.
    from html.parser import HTMLParser
    class Canonical(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tokens=[]
        def handle_starttag(self,tag,attrs):
            self.tokens.append(("start",tag,sorted(attrs,key=lambda x:(x[0],x[1] or ""))))
        def handle_startendtag(self,tag,attrs):
            self.handle_starttag(tag,attrs)
            if tag not in ("area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"):
                self.handle_endtag(tag)
        def handle_endtag(self,tag):
            self.tokens.append(("end",tag))
        def handle_data(self,data):
            # Ignore whitespace outside the HTML body only; preserve text spacing.
            self.tokens.append(("text",data))
        def handle_comment(self,data):
            self.tokens.append(("comment",data.strip()))
        def handle_decl(self,decl):
            self.tokens.append(("decl",decl))
        def handle_pi(self,data):
            self.tokens.append(("pi",data))
        def unknown_decl(self,data):
            self.tokens.append(("unknown",data))
    p=Canonical()
    p.feed(raw.replace("\r\n","\n").replace("\r","\n").strip())
    p.close()
    return json.dumps(p.tokens,ensure_ascii=False,separators=(",",":"))

def plain_field(value):
    from html import unescape
    return unescape(value).replace("\r\n","\n").strip() if isinstance(value,str) else value

def live_fields(obj,from_post=False):
    fields={}
    for k in ("title","excerpt"):
        fields[k]=plain_field((obj.get(k) or {}).get("raw","") if from_post else obj[k])
    fields["meta"]={k:plain_field((obj.get("meta") or {}).get(k)) for k in LIVE_META_KEYS}
    for k in ("tags","categories"):
        fields[k]=sorted(int(v) for v in obj.get(k,[]))
    fields["featured_media"]=int(obj.get("featured_media") or 0)
    return fields

def live_fingerprint(fields):
    return digest(json.dumps(fields,sort_keys=True,ensure_ascii=False,separators=(",",":")))

def live_content(article,payload):
    raw=article["content"]
    if not owned(raw,article["slug"]): raise ValueError("Generated article marker invalid")
    body=raw.split(" -->",1)[1]
    body=f"<!-- dataloka-weather-live:{live_fingerprint(live_fields(payload))} -->"+body
    return f"<!-- dataloka-weather:{article['slug']}:{digest(canonical_html(body))} -->"+body

def live_owned(post,slug):
    raw=(post.get("content") or {}).get("raw","").strip()
    if post.get("slug")!=slug: return False
    outer=re.match(r"<!-- dataloka-weather:"+re.escape(slug)+r":([0-9a-f]{64}) -->",raw)
    if not outer: return False
    body=raw[outer.end():]
    if outer.group(1) not in (digest(body),digest(canonical_html(body))): return False
    marker=re.match(r"<!-- dataloka-weather-live:([0-9a-f]{64}) -->",body)
    if not marker:
        marker=re.search(r"<!-- dataloka-weather-live:([0-9a-f]{64}) -->$",body)
    return bool(marker and marker.group(1)==live_fingerprint(live_fields(post,True)))

def verify_live(post,payload,allowed_status):
    if post.get("status") not in allowed_status:
        raise ValueError("WordPress publication verification failed: unexpected status")
    if post.get("slug")!=payload["slug"]:
        raise ValueError("WordPress publication verification failed: slug")
    actual=live_fields(post,True)
    expected=live_fields(payload)
    different=[k for k in ("title","excerpt","tags","categories","featured_media") if actual[k]!=expected[k]]
    different.extend(k for k in LIVE_META_KEYS if actual["meta"][k]!=expected["meta"][k])
    if different:
        raise ValueError("WordPress publication verification failed: fields "+", ".join(different))
    raw=(post.get("content") or {}).get("raw","")
    if canonical_html(raw)!=canonical_html(payload["content"]):
        raise ValueError("WordPress publication verification failed: HTML structure, attributes, text or markers changed")
    if not live_owned(post,payload["slug"]):
        raise ValueError("WordPress publication verification failed: ownership fingerprint")

def save_live(wp,article,jpg,now):
    slug=article["slug"]
    city_name=article.get("city","Jakarta")
    today=now.astimezone(city_tz(city_name)).date()
    if today.isoformat()<LIVE_START or city_name not in CITY_AREAS or slug!=forecast_slug(city_name,today):
        raise ValueError("Automatic publication not authorized for this date or city")
    existing_slug,found=find_forecast(wp,city_name,today)
    if len(found)>1: raise ValueError("Duplicate slug")
    if existing_slug!=slug:
        return {"result":"skip-existing-legacy-slug","id":found[0]["id"],"slug":existing_slug}
    old=None
    if found:
        old=wp.get_post(found[0]["id"])
        if old.get("status") not in ("draft","publish") or not live_owned(old,slug):
            return {"result":"skip-existing-editorial","id":old["id"]}
    tags=resolve_weather_tags(wp,article["tags"])
    category=wp.category_id("berita")
    mid=upload(wp,article,jpg)
    payload={k:article[k] for k in ("title","slug","excerpt","meta")}
    payload.update({"categories":[category],"tags":tags,"featured_media":mid})
    payload["content"]=live_content(article,payload)
    if old:
        current=wp.get_post(old["id"])
        if current.get("status")!=old.get("status") or current.get("modified_gmt")!=old.get("modified_gmt") or not live_owned(current,slug) or live_fields(current,True)!=live_fields(old,True) or current.get("content")!=old.get("content"):
            return {"result":"skip-concurrent-editor-change","id":old["id"]}
        ident=int(current["id"])
        if canonical_html((current.get("content") or {}).get("raw",""))!=canonical_html(payload["content"]):
            wp.call("POST",f"posts/{ident}",payload=payload)
    else:
        saved=wp.call("POST","posts",payload={**payload,"status":"draft"})
        ident=int(saved["id"])
    confirmed=wp.get_post(ident)
    verify_live(confirmed,payload,("draft","publish"))
    if confirmed["status"]=="draft":
        latest=wp.get_post(ident)
        verify_live(latest,payload,("draft",))
        if latest.get("modified_gmt")!=confirmed.get("modified_gmt"):
            raise ValueError("WordPress draft changed during publication verification")
        wp.call("POST",f"posts/{ident}",payload={"status":"publish"})
        confirmed=wp.get_post(ident)
        verify_live(confirmed,payload,("publish",))
        result="published"
    else:
        result="published-updated" if old and (old.get("content") or {}).get("raw")!=payload["content"] else "published-unchanged"
    return {"result":result,"id":ident,"slug":slug,"yoast_verified":True,"featured_image_verified":True}

def publish_trial(wp,city_name,now):
    if now.astimezone(TZ).date().isoformat()!="2026-11-28" or city_name not in ("Bandung","Surabaya","Semarang","Medan"):
        raise ValueError("Trial publication not authorized for this city or date")
    slug="prakiraan-cuaca-"+city_name.casefold().replace(" ","-")+"-2026-11-28"
    found=wp.find_slug(slug)
    if len(found)!=1: raise ValueError("Expected exactly one trial article")
    ident=int(found[0]["id"])
    post=wp.get_post(ident)
    raw=(post.get("content") or {}).get("raw","")
    if post.get("slug")!=slug or post.get("status") not in ("draft","publish") or not owned(raw,slug):
        raise ValueError("Trial article ownership or status could not be verified")
    fields=live_fields(post,True)
    if not fields["featured_media"] or not fields["tags"] or wp.category_id("berita") not in fields["categories"]:
        raise ValueError("Trial article image, tags or category missing")
    if fields["meta"]["_yoast_wpseo_focuskw"]!=f"prakiraan cuaca {city_name} hari ini" or fields["meta"]["_yoast_wpseo_title"]!=f"BMKG: Prakiraan Cuaca {city_name} 28 November 2026" or not fields["meta"]["_yoast_wpseo_metadesc"]:
        raise ValueError("Trial article Yoast metadata not verified")
    if "dataloka-weather-protected:start" not in raw or "dataloka-weather-protected:end" not in raw:
        raise ValueError("Trial article final dashboard not verified")
    if post["status"]=="draft":
        current=wp.get_post(ident)
        if current.get("status")!="draft" or current.get("modified_gmt")!=post.get("modified_gmt") or current.get("slug")!=slug or (current.get("content") or {}).get("raw")!=raw or live_fields(current,True)!=fields:
            raise ValueError("Trial article changed during verification")
        wp.call("POST",f"posts/{ident}",payload={"status":"publish"})
    confirmed=wp.get_post(ident)
    if confirmed.get("status")!="publish" or confirmed.get("slug")!=slug or (confirmed.get("content") or {}).get("raw")!=raw or live_fields(confirmed,True)!=fields:
        raise ValueError("Trial publication not verified")
    return {"result":"published" if post["status"]=="draft" else "already-published","id":ident,"slug":slug,"link":confirmed.get("link"),"yoast_verified":True,"featured_image_verified":True}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--city",choices=list(CITY_AREAS),default="Jakarta"); mode=p.add_mutually_exclusive_group(); mode.add_argument("--draft",action="store_true"); mode.add_argument("--publish-scheduled",action="store_true"); mode.add_argument("--publish-trial",action="store_true"); args=p.parse_args()
    now=datetime.now(city_tz(args.city))
    if args.publish_trial:
        wp=WPClient(os.getenv("DATALOKA_WP_USERNAME"),os.getenv("DATALOKA_WP_APP_PASSWORD"))
        print(json.dumps(publish_trial(wp,args.city,now),ensure_ascii=False))
        return
    data=[]
    for area in CITY_AREAS[args.city]:
        data.append(parse(get_json(API+area[2]),area,now,args.city))
        time.sleep(1)
    article=build(data,now,args.city)
    jpg=cover(article)
    OUT.mkdir(exist_ok=True)
    (OUT/"article.json").write_text(json.dumps(article,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"cover.jpg").write_bytes(jpg)
    result={"result":"preview","slug":article["slug"],"asset":article["asset"],"bytes":len(jpg)}
    if args.publish_scheduled or args.draft:
        wp=WPClient(os.getenv("DATALOKA_WP_USERNAME"),os.getenv("DATALOKA_WP_APP_PASSWORD"))
        result=save_live(wp,article,jpg,now) if args.publish_scheduled else save(wp,article,jpg)
    print(json.dumps(result,ensure_ascii=False))
if __name__=="__main__": main()
