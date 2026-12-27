# Scientific limitations and conventions

GeneLens v0.2 is intended for educational and research exploration, not for clinical diagnosis, variant pathogenicity assessment or patient care.

- Input: IUPAC DNA alphabet (ACGTRYSWKMBDHVN); whitespace ignored.
- GC and AT percentages: denominator is the count of unambiguous A/C/G/T bases, **not** the full sequence length when ambiguous symbols are present. If that denominator is zero, percentages are undefined.
- RNA transcription: a simple coding-strand T-to-U substitution, not a biological transcript reconstruction or splicing analysis.
- Reverse complement: IUPAC ambiguity-aware.
- Translation: six frames with the standard genetic code. An ambiguous codon is represented as X. No organism-specific genetic code selection in v0.2.
- ORF candidates: ATG-initiated reading frames terminated by the first in-frame TAA/TAG/TGA codon on either strand. Positions use 1-based inclusive coordinates on the original input. Overlapping start candidates can occur. A candidate is not a proven biological gene.
- ORF output is limited to the 200 longest candidates for display. This is not exhaustive for densely coding sequences.
- FASTA file limit: 2 MB; up to 30 records; individual sequence limit: one million bases.
- No quality-score handling (FASTQ), alignment, BLAST, NCBI retrieval, clinical variant interpretation or genome annotation.

Inputs are processed by this API for the requested analysis; there is no persistent database or user account in v0.2. Users should **not** upload identifiable personal genetic information or unpublished sensitive data to a public demo deployment.

For any scientific use, validate results independently against reference software and documented test sequences.
