# SlipSurfaceIQ Wall

Bağımsız, yerel **Python / PySide6** geoteknik mühendislik masaüstü uygulaması (**İstinat Duvarı** · Nordic Dark · TR / EN).

Standalone native **Python / PySide6** geotechnical desktop application (**Retaining Wall**).

---

## Özellikler / Features

- **Mühendislik Motoru**: Betonarme istinat duvarı stabilite, TBDY 2018 deprem, donatı tasarımı ve DXF (Reinforced concrete retaining wall stability, seismic spectrum, rebar design & DXF).
- **Gömülü İnteraktif Grafikler**: PySide6 içine doğrudan gömülü Matplotlib (`FigureCanvasQTAgg`) ile yakınlaştırma, kaydırma, sıfırlama, canlı koordinat okuma ve PNG kaydı.
- **Ön Boyut Önerisi & DXF Çizim**: Duvar yüksekliğine göre otomatik ön boyutlandırma ve AutoCAD DXF donatı çizimi dışa aktarma.
- **Raporlama ve Proje Dosyaları**: Tek tıkla **PDF**, **HTML** ve **DOCX** hesap raporu dışa aktarma; `.wall` / `.json` proje kaydetme ve açma.
- **Arayüz**: Sadece **Nordic Dark** tasarım dili ve canlı **Türkçe / English** dil geçişi.

---

## Ekran Görüntüleri / Screenshots

| Özet ve KPI Kartları | İnteraktif Grafikler |
| --- | --- |
| ![Summary](docs/screenshots/wall-summary-dark.png) | ![Chart](docs/screenshots/wall-chart-dark.png) |

---

## Kurulum ve Çalıştırma / Install & Run

```bash
python -m pip install -r requirements.txt
python main.py
```

Diğer komutlar:

```bash
python main.py --lang en
python main.py gui project.wall
python -m wall_app
python main.py example -o demo.wall
python main.py --lang tr run demo.wall -o rapor.pdf
```

---

## Testler / Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
ruff check main.py wall_app/ui wall_app/cli.py tests/test_ui.py scripts
```

---

## Lisans / License

Copyright © 2026 **Hasan Deniz Altuntaş**.
Özgün kaynak kodu **GNU Affero General Public License, Version 3 only (`AGPL-3.0-only`)** ile lisanslanmıştır. Bkz. [LICENSE](LICENSE), [NOTICE](NOTICE) ve [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
