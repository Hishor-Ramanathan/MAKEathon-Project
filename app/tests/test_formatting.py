from formatting import company_name
from quickcheck import EVALUATION_REQUEST


def test_quickcheck_without_steckbrief_names_no_company():
    assert company_name(EVALUATION_REQUEST + "\n\nStrategie\n...") == ""
    assert company_name("GA Weissenstein GmbH, Solothurn. 40 Mitarbeitende") == "GA Weissenstein GmbH, Solothurn"


def test_fragebogen_names_the_company_from_its_unternehmensinformationen():
    steckbrief = ("Angaben aus dem Methoden-Fragebogen (KI-4-KMU-Methodenkatalog, vertiefte Variante). Nicht ...\n"
                  "\n1.1.1 Unternehmen verstehen\n- Unternehmensinformationen: Bergbahn AG, Engelberg. 80 Leute")
    assert company_name(steckbrief) == "Bergbahn AG, Engelberg"
    assert company_name("Angaben aus dem Methoden-Fragebogen ...\n- Digitalisierungsgrad: hoch") == ""
