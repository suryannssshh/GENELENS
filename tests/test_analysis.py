import pytest
from genelens.analysis import analyze, clean_sequence, reverse_complement, translate, find_orfs, parse_fasta

def test_sequence_cleanup():
    assert clean_sequence(" atg\ncc ") == "ATGCC"

def test_invalid_character():
    with pytest.raises(ValueError, match="Invalid DNA"):
        clean_sequence("ATGX")

def test_empty_sequence():
    with pytest.raises(ValueError):
        clean_sequence("")

def test_gc_percent_correct():
    assert analyze("ATGGCTTAA")["gc_percent"] == 33.33

def test_gc_percent_twelve_bases():
    assert analyze("ATGGCTTAACCG")["gc_percent"] == 50.0

def test_reverse_complement():
    assert reverse_complement("ATGC") == "GCAT"

def test_ambiguous_complement():
    assert reverse_complement("ARYN") == "NRYT"

def test_ambiguous_gc_denominator():
    result=analyze("GCNN")
    assert result["gc_percent"] == 100.0
    assert result["ambiguous_count"] == 2

def test_no_known_bases():
    assert analyze("NNN")["gc_percent"] is None

def test_transcription():
    assert analyze("ATGC")["rna"] == "AUGC"

def test_translation():
    assert translate("ATGGCTTAA") == "MA*"

def test_frames_six():
    assert len(analyze("ATGGCTTAA")["frames"]) == 6

def test_forward_orf():
    result=find_orfs("ATGGCTTAA")
    assert result[0]["start"] == 1
    assert result[0]["end"] == 9
    assert result[0]["protein"] == "MA*"

def test_reverse_orf():
    assert any(x["strand"]=="-" for x in find_orfs("TTAAGCCAT"))

def test_fasta_multiple():
    records=parse_fasta(">one\nATGC\n>two\nGGCC")
    assert len(records)==2
    assert records[1][0]=="two"

def test_invalid_fasta():
    with pytest.raises(ValueError):
        parse_fasta("ATGC")

def test_fasta_empty_record():
    with pytest.raises(ValueError):
        parse_fasta(">one\n>two\nATGC")

def test_fasta_ambiguous():
    assert parse_fasta(">one\nacgtn") == [("one","ACGTN")]
