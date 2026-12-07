# Dataloka City Weather

Pilot pratinjau prakiraan cuaca kota dari [API Data Terbuka BMKG](https://data.bmkg.go.id/prakiraan-cuaca/). Cakupan: 52 wilayah, masing-masing lima lokasi sampel, dalam WIB, WITA, dan WIT.

- `python check_preview.py` menguji seluruh target dengan data sintetis, termasuk penolakan kode lokasi yang salah.
- `python forecast_preview.py --city Jakarta` menguji satu kota dengan sumber resmi. Tidak ada penulisan ke WordPress.
- GitHub Actions menguji data sintetis saat kode pilot berubah. Uji API langsung hanya dijalankan secara manual.

Pilot ini tidak memiliki akses tulis WordPress dan tidak mengganti jadwal penerbitan yang berjalan.
