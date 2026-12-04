from app.extraction.locate import locate

# Trecho real de data/parsed/371-DISSERT-Mario-Florencio-2021.jsonl (Tabela 1).
TABLE = (
    "Tabela 1: Propriedades da matriz sólida\n"
    "|Col1|GrupoPetrofísico|Col3|V nCl|ρm(g/cm3)|\n"
    "|---|---|---|---|---|\n"
    "||**Arenitos Limpos**||<0,02|2,65|\n"
    "||**Wackes**||0,12 – 0,30|2,67|\n"
    "||**Folhelhos com**|0,30 – 0,45|0,30 – 0,45|2,73|\n"
    "||**Folhelhos Puro**||1,00|2,73|"
)


# --- locate ---------------------------------------------------------------

def test_locate_single_occurrence():
    loc = locate("2,67", TABLE)
    assert loc.status == "located"
    assert TABLE[slice(*loc.span)] == "2,67"


def test_locate_accepts_other_decimal_separator():
    assert locate("2.67", TABLE).status == "located"


def test_locate_rejects_invented_or_changed_digits():
    assert locate("2,76", TABLE).status == "not_found"
    assert locate("2,6", TABLE).status == "not_found"  # não casa dentro de "2,65"


def test_locate_does_not_match_inside_larger_number():
    assert locate("2,4", "Vp = 12,45 km/s").status == "not_found"
    assert locate("2,4", "Vp = 2,45 km/s").status == "not_found"


def test_locate_range_with_different_dash():
    assert locate("0,12-0,30", TABLE).status == "located"


def test_locate_uses_sample_to_disambiguate():
    assert locate("2,73", TABLE).status == "ambiguous"
    loc = locate("2,73", TABLE, sample="Folhelhos Puro")
    assert loc.status == "located"
    line = TABLE[TABLE.rfind("\n", 0, loc.span[0]) + 1 :]
    assert line.startswith("||**Folhelhos Puro**")


def test_locate_without_number():
    assert locate("n/a", TABLE).status == "not_found"
