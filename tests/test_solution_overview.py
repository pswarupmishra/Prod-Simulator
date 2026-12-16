from pathlib import Path

from pypdf import PdfReader


def test_executive_document_is_packaged_with_all_ten_pages():
    root = Path(__file__).resolve().parents[1]
    document = root / 'frontend/public/documents/vizflow-opssim-solution-overview.pdf'
    reader = PdfReader(document)
    assert len(reader.pages) == 10
    assert all(float(page.mediabox.width) == 960 for page in reader.pages)
    assert all(float(page.mediabox.height) == 540 for page in reader.pages)
    assert all((document.parent / 'solution-overview' / f'page-{i}.png').is_file() for i in range(1,11))
    content = '\n'.join(page.extract_text() for page in reader.pages)
    for expected in ['CIO', 'COO', 'VJNR', 'Monte Carlo', 'Time series', 'Distribution',
                     '14,500', '16,000', '183 context periods', 'Production/commercial rollout']:
        assert expected in content
    assert 'Gartner' not in content


def test_product_showcase_pages_embed_real_screenshots():
    root = Path(__file__).resolve().parents[1]
    directory = root / 'frontend/public/documents'
    reader = PdfReader(directory / 'vizflow-opssim-solution-overview.pdf')
    for page_index, filename in [(2, 'workbook.png'), (4, 'pattern-selection.png'), (7, 'validation.png')]:
        assert (directory / 'screenshots' / filename).is_file()
        assert len(list(reader.pages[page_index].images)) >= 1
    assert 'Demo results shown, not plant-performance claims' in reader.pages[7].extract_text()
    workflow = reader.pages[5].extract_text()
    for step in ['Select scenario', 'Prepare historical data', 'Create the simulation',
                 'Prepare future X inputs', 'Save the simulation run', 'Run and review prediction']:
        assert step in workflow
