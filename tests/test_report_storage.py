from concurrent.futures import ThreadPoolExecutor
from vizflow.report_storage import saved_report


def test_report_survives_new_calls_and_different_databases_are_isolated(tmp_path):
    original=b'%PDF-1.4\noriginal saved report'
    assert saved_report('demo','prediction',lambda:original,tmp_path)==original
    def should_not_rebuild():
        raise AssertionError('Stored report must not be regenerated')
    assert saved_report('demo','prediction',should_not_rebuild,tmp_path)==original
    assert saved_report('primary','prediction',lambda:b'%PDF-1.4\nprimary',tmp_path)!=original
    assert len(list(tmp_path.rglob('*.pdf')))==2
    assert not list(tmp_path.rglob('*.tmp'))


def test_concurrent_downloads_publish_complete_pdf_without_path_traversal(tmp_path):
    def download(i):
        return saved_report('demo','../../outside',lambda:b'%PDF-1.4\n'+bytes([i])*1000,tmp_path)
    with ThreadPoolExecutor(max_workers=4) as executor:
        results=list(executor.map(download,range(8)))
    assert all(r==results[0] for r in results)
    assert len(list(tmp_path.rglob('*.pdf')))==1
    assert not list(tmp_path.rglob('*.tmp'))
