# Paket Uji xtUML to Go Compiler — Phase 3B

Paket ini dibuat untuk menguji fitur yang saat ini didukung compiler.

## Cara menjalankan

1. Extract ZIP ke folder project atau gunakan folder ini sebagai project test.
2. Install dependency bila diperlukan:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Jalankan acceptance test:

   ```powershell
   python run_acceptance_tests.py
   ```

4. Jalankan GUI:

   ```powershell
   python main.py
   ```

5. Buka setiap file `.xtuml` dari folder `examples` melalui GUI, compile, lalu periksa tab Go Output dan Diagram Preview.

## Pemetaan cakupan pengujian

| Fitur | File uji | Yang harus terlihat / terjadi |
|---|---|---|
| Class diagram | `01_full_feature_model.xtuml`, `02_class_relationships.xtuml` | Semua class, atribut, operasi, relasi |
| State diagram | `01_full_feature_model.xtuml`, `03_state_machine.xtuml` | Initial, states, transitions, guard, entry/exit action |
| Action diagram | `01_full_feature_model.xtuml`, `04_action_language.xtuml` | START/END, assignment, IF/ELSE, WHILE, RETURN |
| Parsing | Semua file positif | Tidak ada ParseError |
| Translasi ke Go | Semua file positif | Go source dihasilkan |
| Multiplicity | `01_full_feature_model.xtuml` | `1`, `0..1`, `1..*`, `0..*` |
| Cardinalitas berbatas | `01_full_feature_model.xtuml` | `2..5` diterima dan direpresentasikan sebagai slice |
| Generalisasi | `01_full_feature_model.xtuml`, `02_class_relationships.xtuml` | Abstract parent menjadi interface Go; specialization menjadi struct |
| Spesialisasi | `01_full_feature_model.xtuml`, `02_class_relationships.xtuml` | Concrete child mengimplementasikan operasi abstract parent |
| Self-association / self-join | `01_full_feature_model.xtuml` | Employee.manager dan Employee.subordinates mengarah ke Employee |

## File negatif (harus ditolak)

File `negative_*.xtuml` sengaja berisi model tidak valid. Compile harus gagal dengan pesan validasi yang relevan:
- `negative_01_unknown_parent.xtuml`: parent class tidak ditemukan.
- `negative_02_invalid_cardinality.xtuml`: batas maksimum lebih kecil daripada minimum.
- `negative_03_missing_state_action.xtuml`: entry action tidak didefinisikan.

## Catatan batasan interpretasi

- Istilah self-join pada paket ini diuji sebagai **self-association** UML: sebuah class memiliki relasi ke class yang sama dengan role berbeda.
- Multiplicity dan cardinality dibaca sebagai batas minimum/maksimum relasi. Code generator saat ini memetakan `0..1` ke pointer, `1` ke nilai tunggal, dan multiplicity dengan maksimum lebih dari satu atau tak terbatas ke slice.
- Rentang seperti `2..5` saat ini direpresentasikan sebagai slice Go; compiler belum membuat pemeriksaan runtime yang memaksa jumlah elemen selalu berada antara 2 dan 5.
- Generalisasi dan spesialisasi diuji pada subset yang didukung: abstract parent mendeklarasikan operasi, concrete child mengimplementasikannya.
- Ini adalah pengujian terhadap subset xtUML yang diimplementasikan project, bukan seluruh fitur UML/xtUML.

## V11 visualization regression checks

Run:

```bash
python -m unittest discover -s tests -v
python run_acceptance_tests.py
```

The visualizer tests also verify that class and behavioral scene connectors are orthogonal (horizontal/vertical segments), that invocation cards retain source context, and that PNG/SVG exports are generated.
