"""Idempotent Neo4j enrichment seeder for Deltarune Secret Bosses (Chapters 1-5).

Adds/updates `aliases`, `exact_location`, `acquisition_method`, `step_by_step_solution`,
`detailed_steps`, `navigation_guide`, `step_order`, `[:CRAFTED_FROM]`, `[:REQUIRES_ITEM]`,
`[:HAS_STAGE]`, and an ONLINE Full-Text Index (`deltaaig_entity_fulltext`) using MERGE & SET
without deleting existing data or labels.

Usage:
    python backend/seed_secret_boss_details.py            # Apply enrichment to Neo4j
    python backend/seed_secret_boss_details.py --dry-run  # Preview operations without writing
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase, WRITE_ACCESS

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings


# ------------------------------------------------------------------
# Structured Enrichment Data for Secret Bosses (Chapters 1 - 5)
# ------------------------------------------------------------------
SECRET_BOSS_CHAINS: list[dict[str, Any]] = [
    # ==============================================================
    # CHAPTER 1: JEVIL (Card Kingdom / Card Castle ???)
    # ==============================================================
    {
        "chapter": 1,
        "route": {
            "name": "Shadow Crystal Route",
            "aliases": ["rute bos rahasia", "secret boss route", "shadow crystal", "jevil quest"],
        },
        "boss": {
            "name": "Jevil",
            "aliases": ["jevil", "bos rahasia chapter 1", "secret boss ch 1", "jester", "penjara jevil"],
            "exact_location": "Card Castle — lantai bawah tanah tersembunyi '??????' (akses lewat lift Card Castle)",
            "acquisition_method": "Buka pintu sel penjara Jevil di lantai '??????' menggunakan Door Key yang diperbaiki oleh Malius dari Broken Key A, Broken Key B, dan Broken Key C.",
        },
        "primary_items": [
            {
                "name": "Door Key",
                "aliases": ["kunci pintu", "kunci jevil", "kunci penjara jevil", "fixed key", "key", "semua kunci jevil"],
                "exact_location": "Ditempa di Malius's Forge (Bake Sale, Scarlet Forest) lalu digunakan pada pintu sel lantai '??????' di Card Castle",
                "acquisition_method": "Kumpulkan ketiga pecahan kunci (Broken Key A, Broken Key B, dan Broken Key C), lalu bawa ke Malius di Bake Sale (Scarlet Forest) untuk diperbaiki menjadi Door Key utuh.",
                "crafted_from": ["Broken Key A", "Broken Key B", "Broken Key C"],
            },
            {
                "name": "Broken Key A",
                "aliases": ["pecahan kunci a", "kunci rusak a", "broken key a", "potongan kunci a", "kunci seam"],
                "exact_location": "Seam's Seap (Toko Seam di Field of Hopes and Dreams)",
                "acquisition_method": "1) Pergi ke lift Card Castle dan pilih lantai '??????' lalu bicara dengan Jevil di balik sel. 2) Kembali ke toko Seam (Seam's Seap) di Field of Hopes and Dreams. 3) Pilih opsi dialog 'Talk' -> 'Strange Prisoner' untuk menerima Broken Key A langsung dari Seam.",
            },
            {
                "name": "Broken Key B",
                "aliases": ["pecahan kunci b", "kunci rusak b", "broken key b", "potongan kunci b", "kunci hutan"],
                "exact_location": "Scarlet Forest — jalur tersembunyi di sisi kanan bawah area penari bintang (Starwalker / ruangan empat jalur setelah ruang puzzle)",
                "acquisition_method": "Di Scarlet Forest (ruangan tepat setelah area dengan penari dan jalur bercabang), ikuti jalan setapak tersembunyi di bagian bawah dekat pepohonan yang tidak dibatasi pagar, lalu ikuti lorong gelap ke peti harta berisi Broken Key B.",
            },
            {
                "name": "Broken Key C",
                "aliases": ["pecahan kunci c", "kunci rusak c", "broken key c", "potongan kunci c", "kunci puzzle field"],
                "exact_location": "Field of Hopes and Dreams — ruangan tersembunyi di bawah area puzzle kartu (Suit Order Puzzle)",
                "acquisition_method": "Pergi ke selatan dari area jalur di Field of Hopes and Dreams menuju ruangan Suit Order Puzzle. Masukkan urutan simbol kartu sesuai petunjuk ruangan lantai Card Castle (Diamond, Heart, Club, Spade) untuk membuka gerbang peti berisi Broken Key C.",
            },
        ],
        "puzzles": [
            {
                "name": "Card Castle Suit Order Puzzle",
                "aliases": ["puzzle kunci c", "suit puzzle", "puzzle simbol kartu", "broken key c puzzle"],
                "exact_location": "Field of Hopes and Dreams (area selatan dekat jalur menuju Great Board)",
                "step_by_step_solution": "1) Amati urutan lantai Card Castle dari bawah ke atas: Lantai 1 (Diamond), Lantai 2 (Heart), Lantai 3 (Club), Lantai 4 (Spade). 2) Di papan puzzle Field, masukkan urutan: Diamond -> Heart -> Club -> Spade. 3) Gerbang terbuka dan ambil Broken Key C dari peti.",
            },
        ],
        "locations": [
            {
                "name": "Card Castle",
                "region": "Card Kingdom",
                "aliases": ["kastil kartu", "card castle", "lantai ??????", "penjara jevil"],
                "navigation_guide": "Gunakan lift di lantai 1F Card Castle dan pilih lantai '??????' untuk turun ke lorong gelap penjara Jevil. Pintu sel berada di ujung kanan lorong.",
            },
            {
                "name": "Scarlet Forest",
                "region": "Card Kingdom",
                "aliases": ["hutan merah", "scarlet forest", "bake sale", "malius forge"],
                "navigation_guide": "Cari jalan setapak tersembunyi tanpa bintang/pembatas di sisi bawah area penari untuk Broken Key B; kunjungi Malius di Bake Sale untuk memperbaiki ketiga Broken Key menjadi Door Key.",
            },
            {
                "name": "Field",
                "region": "Card Kingdom",
                "aliases": ["field of hopes and dreams", "seam's seap", "toko seam"],
                "navigation_guide": "Kunjungi Seam's Seap untuk mengambil Broken Key A setelah berbicara dengan Jevil, serta area selatan Field untuk menyelesaikan Suit Order Puzzle demi Broken Key C.",
            },
        ],
        "route_stages": [
            {
                "stage_name": "Ch 1 Secret: Bicara dengan Jevil di Lantai ??????",
                "step_order": 1,
                "chapter": 1,
                "detailed_steps": "Capai Card Castle 1F, masuk ke lift sebelah kanan, lalu pilih lantai '??????'. Berjalan ke kanan dan bicara dengan Jevil di balik pintu sel untuk memicu pencarian kunci.",
                "location": "Card Castle",
                "items": ["Door Key"],
            },
            {
                "stage_name": "Ch 1 Secret: Ambil Broken Key A dari Seam",
                "step_order": 2,
                "chapter": 1,
                "detailed_steps": "Fast-travel atau kembali ke Seam's Seap di Field of Hopes and Dreams. Pilih 'Talk' lalu 'Strange Prisoner' sehingga Seam memberikan Broken Key A beserta petunjuk lokasi kunci lainnya.",
                "location": "Field",
                "items": ["Broken Key A"],
            },
            {
                "stage_name": "Ch 1 Secret: Temukan Broken Key B di Scarlet Forest",
                "step_order": 3,
                "chapter": 1,
                "detailed_steps": "Pergi ke Scarlet Forest di area jalur bercabang dengan penari. Susuri celah tersembunyi di sisi bawah pepohonan menuju ruangan gelap berisi peti Broken Key B.",
                "location": "Scarlet Forest",
                "items": ["Broken Key B"],
            },
            {
                "stage_name": "Ch 1 Secret: Selesaikan Suit Puzzle untuk Broken Key C",
                "step_order": 4,
                "chapter": 1,
                "detailed_steps": "Buka area Suit Order Puzzle di selatan Field of Hopes and Dreams. Masukkan urutan Diamond, Heart, Club, Spade untuk membuka gerbang dan ambil Broken Key C.",
                "location": "Field",
                "puzzle": "Card Castle Suit Order Puzzle",
                "items": ["Broken Key C"],
            },
            {
                "stage_name": "Ch 1 Secret: Tempa Door Key di Malius & Buka Sel Jevil",
                "step_order": 5,
                "chapter": 1,
                "detailed_steps": "Bawa Broken Key A, B, dan C ke Malius di Bake Sale (Scarlet Forest) lalu pilih opsi 'Fix Us' untuk membentuk Door Key. Kembali ke lift Card Castle lantai '??????' dan gunakan Door Key pada pintu sel untuk melawan Jevil.",
                "location": "Card Castle",
                "items": ["Door Key"],
            },
        ],
    },
    # ==============================================================
    # CHAPTER 2: SPAMTON NEO (Cyber World / Queen's Mansion Basement)
    # ==============================================================
    {
        "chapter": 2,
        "route": {
            "name": "Shadow Crystal Route",
            "aliases": ["rute bos rahasia", "secret boss route", "spamton neo quest"],
        },
        "boss": {
            "name": "Spamton NEO",
            "aliases": ["spamton neo", "bos rahasia chapter 2", "secret boss ch 2", "basement boss"],
            "exact_location": "Queen's Mansion Basement (ruang bawah tanah tersembunyi di balik lukisan/saklar ruangan Swatchling)",
            "acquisition_method": "Beli KeyGen di Spamton's Shop (Trash Zone), buka pintu basement Queen's Mansion, ambil Empty Disk dari tubuh NEO, kembali ke Spamton untuk mengubahnya menjadi Loaded Disk, lalu pasang kembali Loaded Disk ke tubuh NEO.",
        },
        "primary_items": [
            {
                "name": "Loaded Disk",
                "aliases": ["loaded disk", "disk terisi", "kaset spamton", "disk neo", "kunci spamton neo"],
                "exact_location": "Spamton's Shop (Trash Zone) -> dipasang kembali di tubuh NEO pada Queen's Mansion Basement",
                "acquisition_method": "Ambil Empty Disk dari ruang bawah tanah Queen's Mansion, lalu bawa ke Spamton's Shop di Trash Zone dan pilih opsi 'Transfer' agar Spamton memindahkan dirinya ke dalam disk menjadi Loaded Disk.",
                "crafted_from": ["Empty Disk"],
            },
            {
                "name": "Empty Disk",
                "aliases": ["empty disk", "disk kosong", "kaset kosong", "disk basement"],
                "exact_location": "Queen's Mansion Basement — di dalam tubuh robot NEO di ujung ruangan paling kanan",
                "acquisition_method": "Buka kunci gerbang basement dengan KeyGen, lewati ruangan teacup ride dan teka-teki saklar, lalu periksa tubuh robot NEO di ujung basement untuk mengambil Empty Disk.",
                "crafted_from": ["KeyGen"],
            },
            {
                "name": "KeyGen",
                "aliases": ["keygen", "kunci basement", "kunci ruang bawah tanah", "kunci spamton", "kunci queen mansion"],
                "exact_location": "Spamton's Shop di Trash Zone (kiri dari area tempat sampah Cyber City)",
                "acquisition_method": "Setelah mengalahkan/menyelamatkan (Spare) Spamton di gang Cyber City, datangi Spamton's Shop di Trash Zone dan beli KeyGen (harga berfluktuasi secara acak dalam KROMER).",
            },
            {
                "name": "ThornRing",
                "aliases": ["thornring", "cincin duri", "item weird route", "snowgrave ring"],
                "exact_location": "Dibeli dari Spamton melalui tempat sampah di dekat area Ferris Wheel / lorong Cyber City pada Weird Route",
                "acquisition_method": "Khusus Weird Route (SnowGrave): bekukan seluruh musuh Cyber City menggunakan IceShock Noelle hingga counter sisa musuh habis, lalu interaksi dengan tempat sampah Spamton untuk membeli ThornRing seharga 1997 KROMER.",
            },
        ],
        "puzzles": [
            {
                "name": "Queen's Mansion Basement Switch & Teacup Puzzle",
                "aliases": ["basement teacup ride", "puzzle basement queen", "saklar lukisan queen mansion"],
                "exact_location": "Queen's Mansion — ruangan kanan dari lobi utama (Entrance) menuju Basement",
                "step_by_step_solution": "1) Di koridor kanan Queen's Mansion (ruangan dengan patung/pelayan Swatch), periksa saklar tersembunyi di balik dinding bergambar Hacker/lukisan untuk membuka tangga bawah tanah. 2) Gunakan KeyGen pada gerbang biru terkunci. 3) Hindari proyektil di wahana Teacup Ride panjang hingga mencapai ruangan tubuh NEO.",
            },
        ],
        "locations": [
            {
                "name": "Trash Zone",
                "region": "Cyber World",
                "aliases": ["trash zone", "toko spamton", "spamton's shop"],
                "navigation_guide": "Gunakan pintu warp di Cyber City menuju Trash Zone lalu berjalan ke kiri menuju pintu toko Spamton's Shop untuk membeli KeyGen dan mentransfer Empty Disk menjadi Loaded Disk.",
            },
            {
                "name": "Mansion Basement",
                "region": "Cyber World",
                "aliases": ["mansion basement", "queen's mansion basement", "ruang bawah tanah queen"],
                "navigation_guide": "Masuk dari ruangan kanan Entrance Queen's Mansion setelah menekan saklar rahasia di dinding. Buka gerbang menggunakan KeyGen, lewati Teacup Ride, ambil Empty Disk, dan pasang kembali Loaded Disk di tubuh NEO.",
            },
        ],
        "route_stages": [
            {
                "stage_name": "Ch 2 Secret: Beli KeyGen di Spamton's Shop (Trash Zone)",
                "step_order": 1,
                "chapter": 2,
                "detailed_steps": "Setelah bertemu Spamton di gang Cyber City (Spare), pergi ke Spamton's Shop di sisi kiri Trash Zone lalu beli item KeyGen.",
                "location": "Trash Zone",
                "items": ["KeyGen"],
            },
            {
                "stage_name": "Ch 2 Secret: Buka Akses Queen's Mansion Basement dengan KeyGen",
                "step_order": 2,
                "chapter": 2,
                "detailed_steps": "Masuk ke ruangan kanan dari Entrance Queen's Mansion, tekan saklar rahasia di dinding untuk membuka ruang bawah tanah, lalu gunakan KeyGen pada gerbang terkunci.",
                "location": "Mansion Basement",
                "puzzle": "Queen's Mansion Basement Switch & Teacup Puzzle",
                "items": ["KeyGen"],
            },
            {
                "stage_name": "Ch 2 Secret: Ambil Empty Disk dari Tubuh NEO",
                "step_order": 3,
                "chapter": 2,
                "detailed_steps": "Lewati rintangan Teacup Ride dan gerbang laser di Mansion Basement, lalu interaksi dengan tubuh NEO di ruang terdalam untuk mengambil Empty Disk.",
                "location": "Mansion Basement",
                "items": ["Empty Disk"],
            },
            {
                "stage_name": "Ch 2 Secret: Ubah Empty Disk menjadi Loaded Disk & Pasang Kembali",
                "step_order": 4,
                "chapter": 2,
                "detailed_steps": "Bawa Empty Disk ke Spamton's Shop di Trash Zone untuk diisi menjadi Loaded Disk. Kembali ke Mansion Basement, masukkan Loaded Disk ke tubuh NEO, lalu berjalan keluar untuk memicu pertarungan Spamton NEO.",
                "location": "Mansion Basement",
                "items": ["Loaded Disk"],
            },
        ],
    },
    # ==============================================================
    # CHAPTER 3: SWORD ROUTE / SHADOW MANTLE & ROARING KNIGHT (TV World)
    # ==============================================================
    {
        "chapter": 3,
        "route": {
            "name": "Sword Route",
            "aliases": ["sword route", "rute pedang", "mantle quest", "bos rahasia chapter 3"],
        },
        "boss": {
            "name": "Roaring Knight",
            "aliases": ["roaring knight", "knight", "bos rahasia chapter 3", "secret boss ch 3", "shadow mantle boss"],
            "exact_location": "TV World — panggung akhir Chapter 3 setelah pertarungan Tenna (persiapan Shadow Mantle dilakukan di Backstage S-Rank Room)",
            "acquisition_method": "Selesaikan seluruh 3 sesi minigame tersembunyi di Backstage S-Rank Room (Sword Route) dengan memperoleh Ice Key dan Shelter Key untuk mengalahkan penjaga Shadow Mantle, lalu kenakan Shadow Mantle saat menghadapi Roaring Knight.",
        },
        "primary_items": [
            {
                "name": "Shadow Mantle",
                "aliases": ["shadow mantle", "mantle", "mantel bayangan", "jubah bayangan", "armor chapter 3"],
                "exact_location": "TV World — Backstage S-Rank Room (ruangan konsol game rahasia di belakang Green Room)",
                "acquisition_method": "Masuk ke S-Rank Room di Green Room (raih peringkat S di papan TV Time atau beli akses), selesaikan rangkaian minigame Sword Route menggunakan Ice Key dan Shelter Key, lalu kalahkan bos penjaga Shadow Mantle di sesi ketiga.",
                "crafted_from": ["Ice Key", "Shelter Key"],
            },
            {
                "name": "Ice Key",
                "aliases": ["ice key", "kunci es", "kunci pertama sword route", "kunci chapter 3"],
                "exact_location": "TV World — Backstage S-Rank Room (Minigame Sword Route Sesi 1)",
                "acquisition_method": "Raih akses ke Backstage S-Rank Room setelah Ronde 1 TV Time, mainkan konsol game asli di ruang belakang, tingkatkan level karakter hingga dapat menebang pepohonan pembatas, lalu buka peti berisi Ice Key.",
            },
            {
                "name": "Shelter Key",
                "aliases": ["shelter key", "kunci bunker", "kunci shelter", "kunci kedua sword route"],
                "exact_location": "TV World — Backstage S-Rank Room (Minigame Sword Route Sesi 2)",
                "acquisition_method": "Kembali ke Backstage S-Rank Room setelah Ronde 2 TV Time, gunakan Ice Key di pintu es dalam minigame untuk memasuki dungeon es, selesaikan labirin es, dan ambil Shelter Key.",
            },
        ],
        "puzzles": [
            {
                "name": "Sword Route Backstage Game Puzzle",
                "aliases": ["puzzle sword route", "backstage game puzzle", "ice maze chapter 3", "puzzle shadow mantle"],
                "exact_location": "Backstage S-Rank Room (Green Room, TV World)",
                "step_by_step_solution": "1) Raih S-Rank pada papan permainan Tenna (atau beli akses di Z-Rank/Pippins) untuk masuk ke pintu S-Rank di Green Room. 2) Pada Sesi 1, naikkan LV dalam minigame untuk memotong pohon dan mengambil Ice Key. 3) Pada Sesi 2, gunakan Ice Key pada pintu es dan ikuti jalur labirin untuk memperoleh Shelter Key. 4) Pada Sesi 3, gunakan Shelter Key untuk membuka ruang bos penjaga Shadow Mantle.",
            },
        ],
        "locations": [
            {
                "name": "Green Room",
                "region": "TV World",
                "aliases": ["green room", "s-rank room", "backstage tv world"],
                "navigation_guide": "Dari lobi Green Room, masuk melalui pintu S-Rank di sisi kanan setelah setiap ronde acara TV Time untuk mengakses ruang konsol tersembunyi Sword Route.",
            },
            {
                "name": "TV Stage",
                "region": "TV World",
                "aliases": ["tv stage", "panggung tenna", "panggung tv world"],
                "navigation_guide": "Area pertunjukan utama Tenna yang mengarah ke klimaks akhir Chapter 3 tempat pertarungan melawan Roaring Knight berlangsung.",
            },
        ],
        "route_stages": [
            {
                "stage_name": "Ch 3 Secret: Buka S-Rank Room & Ambil Ice Key (Sesi 1)",
                "step_order": 1,
                "chapter": 3,
                "detailed_steps": "Dapatkan peringkat S pada Ronde 1 TV Time (atau beli tiket akses), masuk ke Backstage S-Rank Room di Green Room, mainkan minigame dan ambil Ice Key.",
                "location": "Green Room",
                "puzzle": "Sword Route Backstage Game Puzzle",
                "items": ["Ice Key"],
            },
            {
                "stage_name": "Ch 3 Secret: Selesaikan Dungeon Es & Ambil Shelter Key (Sesi 2)",
                "step_order": 2,
                "chapter": 3,
                "detailed_steps": "Setelah Ronde 2 TV Time, kembali ke Backstage S-Rank Room, buka pintu es memakai Ice Key dalam minigame, lalu selesaikan area es untuk memperoleh Shelter Key.",
                "location": "Green Room",
                "items": ["Shelter Key"],
            },
            {
                "stage_name": "Ch 3 Secret: Kalahkan Penjaga & Dapatkan Shadow Mantle (Sesi 3)",
                "step_order": 3,
                "chapter": 3,
                "detailed_steps": "Masuk ke ruang konsol Backstage pada Sesi 3, gunakan Shelter Key untuk memasuki bunker dalam minigame, kalahkan penjaga bayangan untuk memperoleh Shadow Mantle.",
                "location": "Green Room",
                "items": ["Shadow Mantle"],
            },
            {
                "stage_name": "Ch 3 Secret: Gunakan Shadow Mantle Melawan Roaring Knight",
                "step_order": 4,
                "chapter": 3,
                "detailed_steps": "Pasang Shadow Mantle pada anggota party utama sebelum mencapai akhir TV Stage agar dapat bertahan dan menumbangkan Roaring Knight untuk memperoleh Shadow Crystal Chapter 3.",
                "location": "TV Stage",
                "items": ["Shadow Mantle"],
            },
        ],
    },
    # ==============================================================
    # CHAPTER 4: HAMMER OF JUSTICE (Dark Sanctuary / Prophecy)
    # ==============================================================
    {
        "chapter": 4,
        "route": {
            "name": "Shadow Crystal Route",
            "aliases": ["rute bos rahasia", "secret boss route", "hammer of justice quest", "sanctuary secret"],
        },
        "boss": {
            "name": "Hammer of Justice",
            "aliases": ["hammer of justice", "gerson", "old man", "bos rahasia chapter 4", "secret boss ch 4"],
            "exact_location": "Dark Sanctuary — Study Room (Ruang Belajar rahasia di balik pintu Golden Piano)",
            "acquisition_method": "Temukan seluruh 3 potongan melodi Golden Piano Sheet di Dark Sanctuary, mainkan melodi lengkap pada Golden Piano untuk membuka Study Room, lalu tantang Hammer of Justice (Gerson).",
        },
        "primary_items": [
            {
                "name": "Golden Piano Melody",
                "aliases": ["golden piano melody", "melodi piano emas", "kunci study room", "kunci chapter 4", "kunci hammer of justice"],
                "exact_location": "Golden Piano di ruang utama Dark Sanctuary",
                "acquisition_method": "Kumpulkan 3 catatan notasi melodi (Sanctuary Sheet Music 1, 2, dan 3) yang tersebar di Dark Sanctuary, lalu mainkan urutannya pada Golden Piano untuk membuka pintu rahasia menuju Study Room.",
                "crafted_from": ["Sanctuary Sheet Music 1", "Sanctuary Sheet Music 2", "Sanctuary Sheet Music 3"],
            },
            {
                "name": "Sanctuary Sheet Music 1",
                "aliases": ["sheet music 1", "notasi melodi 1", "kunci melodi 1", "partitur 1"],
                "exact_location": "Dark Sanctuary — ruangan perpustakaan / lorong barat lantai awal",
                "acquisition_method": "Periksa rak buku dan organ musik di sisi barat Dark Sanctuary serta selesaikan saklar lonceng untuk mencatat bagian pertama melodi Golden Piano.",
            },
            {
                "name": "Sanctuary Sheet Music 2",
                "aliases": ["sheet music 2", "notasi melodi 2", "kunci melodi 2", "partitur 2"],
                "exact_location": "Dark Sanctuary — area panjat gelap di sisi timur (jalur air terjun / pilar)",
                "acquisition_method": "Gunakan kemampuan memanjat di dinding bercahaya pada sisi timur Dark Sanctuary menuju ceruk tersembunyi yang berisi bagian kedua melodi Golden Piano.",
            },
            {
                "name": "Sanctuary Sheet Music 3",
                "aliases": ["sheet music 3", "notasi melodi 3", "kunci melodi 3", "partitur 3"],
                "exact_location": "Dark Sanctuary — ruangan tersembunyi di balik air terjun / jendela kaca patri",
                "acquisition_method": "Ikuti jalur rahasia di balik kaca patri / air terjun pada lantai atas Dark Sanctuary untuk memperoleh bagian ketiga melodi Golden Piano.",
            },
        ],
        "puzzles": [
            {
                "name": "Dark Sanctuary Golden Piano Puzzle",
                "aliases": ["golden piano puzzle", "puzzle piano emas", "puzzle hammer of justice", "puzzle chapter 4"],
                "exact_location": "Dark Sanctuary (ruangan Golden Piano sebelum Study Room)",
                "step_by_step_solution": "1) Kumpulkan ketiga fragmen melodi (Sanctuary Sheet Music 1, 2, dan 3) di Dark Sanctuary. 2) Interaksi dengan Golden Piano di ruang tengah. 3) Mainkan rangkaian notasi sesuai gabungan ketiga partitur untuk membuka pintu menuju Study Room tempat Hammer of Justice menunggu.",
            },
        ],
        "locations": [
            {
                "name": "Dark Sanctuary",
                "region": "Prophecy",
                "aliases": ["dark sanctuary", "sanctuary", "study room", "gereja hometown dark world"],
                "navigation_guide": "Dari aula utama Dark Sanctuary, jelajahi sayap barat, dinding panjat timur, dan jalur rahasia kaca patri untuk mengumpulkan 3 melodi, lalu kembali ke Golden Piano di pusat aula untuk membuka Study Room.",
            },
        ],
        "route_stages": [
            {
                "stage_name": "Ch 4 Secret: Kumpulkan 3 Fragmen Melodi di Dark Sanctuary",
                "step_order": 1,
                "chapter": 4,
                "detailed_steps": "Jelajahi Dark Sanctuary untuk mengumpulkan Sanctuary Sheet Music 1 (sayap barat), Sanctuary Sheet Music 2 (jalur panjat timur), dan Sanctuary Sheet Music 3 (jalur rahasia kaca patri).",
                "location": "Dark Sanctuary",
                "items": ["Sanctuary Sheet Music 1", "Sanctuary Sheet Music 2", "Sanctuary Sheet Music 3"],
            },
            {
                "stage_name": "Ch 4 Secret: Mainkan Golden Piano untuk Membuka Study Room",
                "step_order": 2,
                "chapter": 4,
                "detailed_steps": "Kembali ke Golden Piano di aula utama Dark Sanctuary dan mainkan gabungan Golden Piano Melody untuk membuka pintu rahasia Study Room.",
                "location": "Dark Sanctuary",
                "puzzle": "Dark Sanctuary Golden Piano Puzzle",
                "items": ["Golden Piano Melody"],
            },
            {
                "stage_name": "Ch 4 Secret: Hadapi Hammer of Justice (Gerson)",
                "step_order": 3,
                "chapter": 4,
                "detailed_steps": "Masuk ke Study Room dan terima tantangan duel dari Hammer of Justice (Gerson) bersama Susie untuk memperoleh Axe of Justice dan Shadow Crystal Chapter 4.",
                "location": "Dark Sanctuary",
                "items": ["Golden Piano Melody"],
            },
        ],
    },
    # ==============================================================
    # CHAPTER 5: FLOWER KINGDOM / FESTIVAL SECRET CHAIN
    # ==============================================================
    {
        "chapter": 5,
        "route": {
            "name": "Shadow Crystal Route",
            "aliases": ["rute bos rahasia", "secret boss route", "flower kingdom secret", "bos rahasia chapter 5"],
        },
        "boss": {
            "name": "Flower Kingdom Secret Boss",
            "aliases": ["bos rahasia chapter 5", "secret boss ch 5", "flower kingdom boss", "festival secret boss"],
            "exact_location": "Flower Kingdom — area rahasia Cliffs (Flower Kingdom)",
            "acquisition_method": "Kumpulkan komponen kunci Flower Kingdom (Golden Petal Key) melalui jalur rahasia Festival & Cliffs (Flower Kingdom) sesuai tahapan rute Chapter 5.",
        },
        "primary_items": [
            {
                "name": "Golden Petal Key",
                "aliases": ["golden petal key", "kunci kelopak emas", "kunci chapter 5", "kunci flower kingdom"],
                "exact_location": "Flower Kingdom — gerbang tersembunyi di Cliffs (Flower Kingdom)",
                "acquisition_method": "Gabungkan Festival Ribbon dan Wilted Blossom di area taman Flower Kingdom untuk membentuk Golden Petal Key guna membuka gerbang rahasia di Cliffs (Flower Kingdom).",
                "crafted_from": ["Festival Ribbon", "Wilted Blossom"],
            },
            {
                "name": "Festival Ribbon",
                "aliases": ["festival ribbon", "pita festival", "item festival chapter 5"],
                "exact_location": "Hometown Festival — area kios perayaan sebelum memasuki Dark World Chapter 5",
                "acquisition_method": "Interaksi dengan kios perayaan dan dialog karakter di Hometown Festival sebelum memasuki Flower Kingdom.",
            },
            {
                "name": "Wilted Blossom",
                "aliases": ["wilted blossom", "bunga layu", "kelopak layu flower kingdom"],
                "exact_location": "Cliffs (Flower Kingdom) — tepi tebing sisi barat",
                "acquisition_method": "Telusuri jalur samping pada Cliffs (Flower Kingdom) di sisi barat untuk menemukan peti berisi Wilted Blossom.",
            },
        ],
        "puzzles": [
            {
                "name": "Flower Kingdom Cliffs Gate Puzzle",
                "aliases": ["puzzle cliffs flower kingdom", "puzzle chapter 5", "puzzle golden petal"],
                "exact_location": "Cliffs (Flower Kingdom)",
                "step_by_step_solution": "1) Bawa Festival Ribbon dari Hometown Festival dan Wilted Blossom dari sisi barat Cliffs (Flower Kingdom). 2) Aktifkan pedestal bunga di dekat gerbang Cliffs untuk membentuk Golden Petal Key dan membuka jalan rahasia.",
            },
        ],
        "locations": [
            {
                "name": "Cliffs",
                "region": "Flower Kingdom",
                "aliases": ["cliffs flower kingdom", "tebing flower kingdom", "flower kingdom cliffs"],
                "navigation_guide": "Berbeda dari Cliffs (Card Kingdom) di Chapter 1, Cliffs (Flower Kingdom) terletak di Dark World Chapter 5; ikuti jalur barat untuk Wilted Blossom dan pedestal gerbang rahasia.",
            },
        ],
        "route_stages": [
            {
                "stage_name": "Ch 5 Secret: Dapatkan Festival Ribbon di Hometown Festival",
                "step_order": 1,
                "chapter": 5,
                "detailed_steps": "Kunjungi area Hometown Festival di awal Chapter 5 dan ambil Festival Ribbon sebelum masuk ke Flower Kingdom.",
                "location": "Cliffs",
                "location_region": "Flower Kingdom",
                "items": ["Festival Ribbon"],
            },
            {
                "stage_name": "Ch 5 Secret: Temukan Wilted Blossom & Bentuk Golden Petal Key",
                "step_order": 2,
                "chapter": 5,
                "detailed_steps": "Di Cliffs (Flower Kingdom), ambil Wilted Blossom di jalur sisi barat lalu gunakan bersama Festival Ribbon pada pedestal gerbang untuk membentuk Golden Petal Key.",
                "location": "Cliffs",
                "location_region": "Flower Kingdom",
                "puzzle": "Flower Kingdom Cliffs Gate Puzzle",
                "items": ["Wilted Blossom", "Golden Petal Key"],
            },
        ],
    },
]


FULLTEXT_INDEX_CYPHER_WITH_ALIASES = (
    "CREATE FULLTEXT INDEX deltaaig_entity_fulltext IF NOT EXISTS "
    "FOR (n:Hero|Boss|Enemy|NPC|Item|Spell|Puzzle|Lore|Chapter|Route|RouteStage|DarkWorld|LightWorld|OST) "
    "ON EACH [n.name, n.title, n.stage_name, n.aliases, n.summary, n.description]"
)

FULLTEXT_INDEX_CYPHER_FALLBACK = (
    "CREATE FULLTEXT INDEX deltaaig_entity_fulltext IF NOT EXISTS "
    "FOR (n:Hero|Boss|Enemy|NPC|Item|Spell|Puzzle|Lore|Chapter|Route|RouteStage|DarkWorld|LightWorld|OST) "
    "ON EACH [n.name, n.title, n.stage_name, n.summary, n.description]"
)


def apply_chain(tx, chain: dict[str, Any]) -> dict[str, int]:
    counts = {"items": 0, "crafted_rels": 0, "puzzles": 0, "locations": 0, "stages": 0}
    chapter_num = chain["chapter"]
    route_cfg = chain["route"]
    boss_cfg = chain["boss"]

    # 1) Ensure Chapter, Route, and Boss nodes exist & enrich properties via MERGE + SET +=
    tx.run(
        """
        MERGE (c:Chapter {number: $chapter})
        MERGE (rt:Route {name: $route_name})
        SET rt.aliases = $route_aliases
        MERGE (b:Boss {name: $boss_name})
        SET b.aliases = $boss_aliases,
            b.exact_location = $boss_location,
            b.acquisition_method = $boss_acq
        MERGE (b)-[:APPEARS_IN]->(c)
        MERGE (rt)-[:INCLUDES_BOSS]->(b)
        """,
        {
            "chapter": chapter_num,
            "route_name": route_cfg["name"],
            "route_aliases": route_cfg.get("aliases", []),
            "boss_name": boss_cfg["name"],
            "boss_aliases": boss_cfg.get("aliases", []),
            "boss_location": boss_cfg.get("exact_location"),
            "boss_acq": boss_cfg.get("acquisition_method"),
        },
    )

    # 2) Enrich Items & [:CRAFTED_FROM] / [:REQUIRES_ITEM] links
    for idx, item in enumerate(chain.get("primary_items", [])):
        tx.run(
            """
            MERGE (i:Item {name: $name})
            SET i.aliases = $aliases,
                i.exact_location = $exact_location,
                i.acquisition_method = $acquisition_method,
                i.chapter = coalesce(i.chapter, $chapter)
            WITH i
            MATCH (c:Chapter {number: $chapter})
            MERGE (i)-[:APPEARS_IN]->(c)
            """,
            {
                "name": item["name"],
                "aliases": item.get("aliases", []),
                "exact_location": item.get("exact_location"),
                "acquisition_method": item.get("acquisition_method"),
                "chapter": chapter_num,
            },
        )
        counts["items"] += 1

        # Link main unlock item (first item or item with crafted_from) to Boss via REQUIRES_ITEM
        if idx == 0 or item.get("crafted_from"):
            tx.run(
                """
                MATCH (b:Boss {name: $boss_name})
                MATCH (i:Item {name: $item_name})
                MERGE (b)-[:REQUIRES_ITEM]->(i)
                """,
                {"boss_name": boss_cfg["name"], "item_name": item["name"]},
            )

        for comp_name in item.get("crafted_from", []):
            tx.run(
                """
                MERGE (parent:Item {name: $parent_name})
                MERGE (comp:Item {name: $comp_name})
                MERGE (parent)-[:CRAFTED_FROM]->(comp)
                """,
                {"parent_name": item["name"], "comp_name": comp_name},
            )
            counts["crafted_rels"] += 1

    # 3) Enrich Puzzles with step_by_step_solution
    for pz in chain.get("puzzles", []):
        tx.run(
            """
            MERGE (p:Puzzle {name: $name})
            SET p.aliases = $aliases,
                p.exact_location = $exact_location,
                p.step_by_step_solution = $solution,
                p.solution = coalesce(p.solution, $solution),
                p.chapter = coalesce(p.chapter, $chapter)
            WITH p
            MATCH (c:Chapter {number: $chapter})
            MERGE (p)-[:APPEARS_IN]->(c)
            """,
            {
                "name": pz["name"],
                "aliases": pz.get("aliases", []),
                "exact_location": pz.get("exact_location"),
                "solution": pz.get("step_by_step_solution"),
                "chapter": chapter_num,
            },
        )
        counts["puzzles"] += 1

    # 4) Enrich DarkWorld / Location nodes with navigation_guide (preserving Cliffs region distinction!)
    for loc in chain.get("locations", []):
        if loc.get("region"):
            tx.run(
                """
                MERGE (l:DarkWorld {name: $name, region: $region})
                SET l.aliases = $aliases,
                    l.navigation_guide = $nav_guide
                """,
                {
                    "name": loc["name"],
                    "region": loc["region"],
                    "aliases": loc.get("aliases", []),
                    "nav_guide": loc.get("navigation_guide"),
                },
            )
        else:
            tx.run(
                """
                MERGE (l:DarkWorld {name: $name})
                SET l.aliases = $aliases,
                    l.navigation_guide = $nav_guide
                """,
                {
                    "name": loc["name"],
                    "aliases": loc.get("aliases", []),
                    "nav_guide": loc.get("navigation_guide"),
                },
            )
        counts["locations"] += 1

    # 5) Enrich ordered RouteStages (step_order ASC) & connect to Route, Boss, Puzzle, Location, Items
    for st in chain.get("route_stages", []):
        tx.run(
            """
            MERGE (rs:RouteStage {stage_name: $stage_name})
            SET rs.step_order = $step_order,
                rs.chapter = $chapter,
                rs.detailed_steps = $detailed_steps
            WITH rs
            MATCH (rt:Route {name: $route_name})
            MERGE (rt)-[:HAS_STAGE]->(rs)
            WITH rs
            MATCH (b:Boss {name: $boss_name})
            MERGE (rs)-[:LEADS_TO]->(b)
            """,
            {
                "stage_name": st["stage_name"],
                "step_order": st["step_order"],
                "chapter": st["chapter"],
                "detailed_steps": st["detailed_steps"],
                "route_name": route_cfg["name"],
                "boss_name": boss_cfg["name"],
            },
        )
        counts["stages"] += 1

        if st.get("puzzle"):
            tx.run(
                """
                MATCH (rs:RouteStage {stage_name: $stage_name})
                MATCH (p:Puzzle {name: $puzzle_name})
                MERGE (rs)-[:SOLVES_PUZZLE]->(p)
                """,
                {"stage_name": st["stage_name"], "puzzle_name": st["puzzle"]},
            )

        if st.get("location"):
            if st.get("location_region"):
                tx.run(
                    """
                    MATCH (rs:RouteStage {stage_name: $stage_name})
                    MATCH (l:DarkWorld {name: $loc_name, region: $region})
                    MERGE (rs)-[:LOCATED_IN]->(l)
                    """,
                    {
                        "stage_name": st["stage_name"],
                        "loc_name": st["location"],
                        "region": st["location_region"],
                    },
                )
            else:
                tx.run(
                    """
                    MATCH (rs:RouteStage {stage_name: $stage_name})
                    MATCH (l:DarkWorld {name: $loc_name})
                    MERGE (rs)-[:LOCATED_IN]->(l)
                    """,
                    {"stage_name": st["stage_name"], "loc_name": st["location"]},
                )

        for item_name in st.get("items", []):
            tx.run(
                """
                MATCH (rs:RouteStage {stage_name: $stage_name})
                MATCH (i:Item {name: $item_name})
                MERGE (rs)-[:REQUIRES_ITEM]->(i)
                """,
                {"stage_name": st["stage_name"], "item_name": item_name},
            )

    return counts


def seed_all(dry_run: bool = False) -> int:
    print("=== DeltaAIG Secret Boss Enrichment Seeder (Chapters 1-5) ===")
    print(f"Target Neo4j URI      : {settings.NEO4J_URI}")
    print(f"Target Neo4j Database : {settings.NEO4J_DATABASE}")

    if dry_run:
        print("\n[DRY-RUN] Previewing enrichment chains (no database writes):")
        for chain in SECRET_BOSS_CHAINS:
            items = ", ".join(i["name"] for i in chain["primary_items"])
            crafted = [
                f"{i['name']} -[:CRAFTED_FROM]-> {i['crafted_from']}"
                for i in chain["primary_items"]
                if i.get("crafted_from")
            ]
            print(
                f"  - Chapter {chain['chapter']} | Boss: {chain['boss']['name']} | "
                f"Items ({len(chain['primary_items'])}): {items} | Stages: {len(chain['route_stages'])}"
            )
            for cr in crafted:
                print(f"      {cr}")
        print(f"  - Full-Text Index: deltaaig_entity_fulltext")
        return 0

    if not settings.NEO4J_PASSWORD or settings.NEO4J_PASSWORD == "isi_password_database":
        print("[FAIL] NEO4J_PASSWORD belum diisi pada file .env.")
        return 1

    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
        connection_timeout=8.0,
    )
    try:
        driver.verify_connectivity()
        with driver.session(database=settings.NEO4J_DATABASE, default_access_mode=WRITE_ACCESS) as session:
            totals = {"items": 0, "crafted_rels": 0, "puzzles": 0, "locations": 0, "stages": 0}
            for chain in SECRET_BOSS_CHAINS:
                res = session.execute_write(apply_chain, chain)
                for k, v in res.items():
                    totals[k] += v
                print(
                    f"[OK] Chapter {chain['chapter']} ({chain['boss']['name']}): "
                    f"items={res['items']}, crafted_rels={res['crafted_rels']}, "
                    f"puzzles={res['puzzles']}, locations={res['locations']}, stages={res['stages']}"
                )

            # Create Full-Text Index for fast Lucene-sanitized retrieval
            try:
                session.run(FULLTEXT_INDEX_CYPHER_WITH_ALIASES).consume()
                print("[OK] Full-Text Index 'deltaaig_entity_fulltext' (with aliases) ensured.")
            except Exception as ft_exc:
                print(f"[WARN] Full-Text Index with aliases failed ({ft_exc}); retrying scalar properties...")
                try:
                    session.run(FULLTEXT_INDEX_CYPHER_FALLBACK).consume()
                    print("[OK] Full-Text Index 'deltaaig_entity_fulltext' (fallback) ensured.")
                except Exception as ft_exc2:
                    print(f"[WARN] Could not create Full-Text Index: {ft_exc2}")

        print(
            f"\n[DONE] Enrichment complete! Totals: "
            f"items={totals['items']}, crafted_from_rels={totals['crafted_rels']}, "
            f"puzzles={totals['puzzles']}, locations={totals['locations']}, route_stages={totals['stages']}"
        )
        return 0
    except Exception as exc:
        print(f"[FAIL] Seeding error ({type(exc).__name__}): {exc}")
        return 1
    finally:
        driver.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Enrich DeltaAIG Neo4j database with Secret Boss Ch 1-5 details.")
    parser.add_argument("--dry-run", action="store_true", help="Preview enrichment without connecting to Neo4j.")
    args = parser.parse_args()
    return seed_all(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
