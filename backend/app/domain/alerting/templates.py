"""Template alert Bahasa Indonesia per level. Subjek diawali '[Rutantara]'."""

from __future__ import annotations

from dataclasses import dataclass

from app.config.constants import LevelBencana


@dataclass
class AlertTemplate:
    subjek: str
    judul: str
    isi: str
    instruksi: list[str]


def render_template(
    level: str,
    lokasi: str | None,
    magnitudo: float | None,
    jarak_km: float | None = None,
    potensi_tsunami: bool = False,
    estimasi_tsunami: bool = False,
    wilayah: str | None = None,
) -> AlertTemplate:
    mag_txt = f"M{magnitudo:.1f}" if magnitudo is not None else "gempa"
    lok = lokasi or wilayah or "wilayah Anda"
    jarak_txt = f", sekitar {jarak_km:.0f} km dari Anda" if jarak_km is not None else ""

    if level == LevelBencana.DARURAT.value:
        tsunami_line = ""
        if potensi_tsunami:
            tsunami_line = "\nBMKG menyatakan gempa BERPOTENSI TSUNAMI. Segera menjauh dari pantai!"
        elif estimasi_tsunami:
            tsunami_line = (
                "\nEstimasi sistem: kemungkinan tsunami (bukan peringatan resmi). Ikuti arahan BMKG."
            )
        return AlertTemplate(
            subjek=f"[Rutantara] DARURAT — Gempa {mag_txt} {lok}",
            judul=f"DARURAT: Gempa {mag_txt} di {lok}",
            isi=(
                f"Terjadi gempa berkekuatan {mag_txt} di {lok}{jarak_txt}.{tsunami_line}\n"
                "Lindungi kepala, menjauh dari bangunan dan kaca. Ikuti jalur evakuasi terdekat."
            ),
            instruksi=[
                "Berlindung di bawah meja kokoh atau lindungi kepala.",
                "Menjauh dari jendela, rak, dan bangunan rapuh.",
                "Bila di pesisir: segera menuju tempat tinggi menjauhi pantai.",
                "Ikuti informasi resmi BMKG dan petugas.",
            ],
        )
    if level == LevelBencana.BESAR.value:
        return AlertTemplate(
            subjek=f"[Rutantara] BESAR — Gempa {mag_txt} {lok}",
            judul=f"Gempa BESAR {mag_txt} di {lok}",
            isi=(
                f"Gempa {mag_txt} terjadi di {lok}{jarak_txt}. "
                "Guncangan kuat mungkin terasa. Tetap tenang dan waspada gempa susulan."
            ),
            instruksi=[
                "Lindungi kepala dan cari perlindungan.",
                "Jauhi bangunan retak dan instalasi listrik.",
                "Siapkan tas siaga dan jalur evakuasi.",
            ],
        )
    if level == LevelBencana.WASPADA.value:
        return AlertTemplate(
            subjek=f"[Rutantara] WASPADA — Gempa {mag_txt} {lok}",
            judul=f"Waspada gempa {mag_txt} di {lok}",
            isi=(
                f"Terdeteksi gempa {mag_txt} di {lok}{jarak_txt}. "
                "Guncangan mungkin ringan. Tetap waspada."
            ),
            instruksi=[
                "Cek kondisi sekitar dan keluarga.",
                "Pantau informasi resmi BMKG.",
            ],
        )
    return AlertTemplate(
        subjek=f"[Rutantara] INFO — Gempa {mag_txt} {lok}",
        judul=f"Info gempa {mag_txt} di {lok}",
        isi=f"Tercatat gempa {mag_txt} di {lok}. Tidak ada indikasi dampak signifikan.",
        instruksi=["Tidak perlu tindakan khusus."],
    )


DISCLAIMER = (
    "Rutantara bukan sistem peringatan resmi. Rujukan resmi: BMKG (bmkg.go.id) dan BNPB."
)


def with_disclaimer(isi: str) -> str:
    return f"{isi}\n\n— {DISCLAIMER}"
