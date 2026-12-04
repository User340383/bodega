"""The NFR-751/752 benchmark harness itself (scoring and the end-to-end run with the mock model).

This proves the harness measures what the SRS asks. It is NOT a benchmark result: the real
targets need 20 real sales-log photos and an authorized provider key (docs/TRACEABILITY.md).
"""
import io
import json

from PIL import Image

from benchmarks.extraction_benchmark import run, score_page
from app.vision import ExtractedLine, ExtractionResult, MockVisionModel


def draft(*lines, status='NEEDS_VERIFICATION'):
    return {'status': status, 'payload': {'lines': list(lines)}}


def high(name, quantity, price):
    return {'itemName': name, 'quantity': quantity, 'unitPrice': price,
            'bands': {'itemName': 'HIGH', 'quantity': 'HIGH', 'unitPrice': 'HIGH'}}


def test_scoring_counts_only_high_fields_and_compares_exactly():
    truth = {'lines': [{'itemName': 'Bread', 'quantity': '3', 'unitPrice': '1.50'}]}
    line = high(' bread ', '3.0', '1.5')
    assert score_page(draft(line), truth) == (3, 3, None)
    wrong = {**high('Bread', '4', '1.50'), 'bands': {'itemName': 'HIGH', 'quantity': 'HIGH', 'unitPrice': 'MEDIUM'}}
    assert score_page(draft(wrong), truth) == (2, 1, None)


def test_unreadable_pages_pass_only_without_rows():
    assert score_page(draft(status='REJECTED'), {'unreadable': True}) == (0, 0, True)
    assert score_page(draft(high('Bread', '1', '1')), {'unreadable': True}) == (0, 0, False)


def test_end_to_end_run_with_the_mock_model(tmp_path):
    for name in ('page01.png', 'blur01.png'):
        out = io.BytesIO()
        Image.new('RGB', (20, 20), 'white').save(out, format='PNG')
        (tmp_path / name).write_bytes(out.getvalue())
    (tmp_path / 'truth.json').write_text(json.dumps({
        'page01.png': {'lines': [{'itemName': 'Bread', 'quantity': '3', 'unitPrice': '1.50'}]},
        'blur01.png': {'unreadable': True}}))
    canned = MockVisionModel(canned=ExtractionResult(overallConfidence=0.9, lines=[ExtractedLine(
        itemName='Bread', quantity=3, unitPrice=1.5, itemNameConfidence=0.9, quantityConfidence=0.9,
        unitPriceConfidence=0.9)]))
    report = run(tmp_path, canned)
    assert report['NFR-751'] == {'highFields': 3, 'highCorrect': 3, 'precision': 1.0, 'target': 0.95, 'passed': True}
    # A model that reads rows from the unreadable page fails NFR-752, and fewer than 10 such pages never pass.
    assert report['NFR-752']['noRows'] == 0 and report['NFR-752']['passed'] is False


def test_synthetic_set_has_the_srs_sizes_and_valid_truth(tmp_path):
    from benchmarks.synthetic_set import build
    from app.privacy import detect_image_type, sanitize_image

    assert build(tmp_path) == {'photos': 30, 'readable': 20, 'unreadable': 10, 'messages': 20}
    truth = json.loads((tmp_path / 'truth.json').read_text())
    assert sum(1 for page in truth.values() if page.get('unreadable')) == 10
    for name, page in truth.items():
        data = (tmp_path / name).read_bytes()
        assert detect_image_type(data) == 'image/jpeg'
        sanitize_image(data)  # every photo passes the production upload checks
        if not page.get('unreadable'):
            assert 3 <= len(page['lines']) <= 7
    messages = json.loads((tmp_path / 'messages.json').read_text())
    assert len(messages) == 20 and all(item['lines'] for item in messages.values())


def test_synthetic_set_is_deterministic(tmp_path):
    from benchmarks.synthetic_set import build

    build(tmp_path / 'a')
    build(tmp_path / 'b')
    for name in ('truth.json', 'messages.json', 'page01_printed.jpg', 'unreadable01_blur.jpg'):
        assert (tmp_path / 'a' / name).read_bytes() == (tmp_path / 'b' / name).read_bytes()


def test_every_contact_in_the_message_set_is_masked_and_sales_survive(tmp_path):
    from benchmarks.extraction_benchmark import run_messages
    from benchmarks.synthetic_set import build
    from app.ingestion import InferenceService

    build(tmp_path)
    messages = json.loads((tmp_path / 'messages.json').read_text())
    model = MockVisionModel()
    report = run_messages(messages, model, InferenceService(model, sleep=lambda _: None))
    assert report['contactsToMask'] == 10 and report['contactsMasked'] == 10
    assert report['salesLinesKeptIntact'] == report['salesLines'] == 53
    # The model only ever received masked text.
    sent = ' '.join(text for kind, text in model.calls if kind == 'text')
    assert '809-555-1234' not in sent and 'maria@example.com' not in sent and '[removed]' in sent


def test_full_report_includes_text_and_statuses(tmp_path):
    from benchmarks.synthetic_set import build

    build(tmp_path)
    report = run(tmp_path, MockVisionModel())
    assert report['pages'] == 30 and report['photoStatuses'] == {'NEEDS_VERIFICATION': 30}
    # The mock cannot read photos, so it must fail NFR-752: the harness does not flatter it.
    assert report['NFR-752'] == {'unreadablePages': 10, 'noRows': 0, 'rate': 0.0, 'target': 0.9, 'passed': False}
    assert report['text']['messages'] == 20 and report['text']['highFields'] > 0


def test_unavailable_provider_yields_no_rows_for_every_photo(tmp_path):
    from benchmarks.synthetic_set import build
    from app.vision import UnavailableVisionModel

    build(tmp_path)
    report = run(tmp_path, UnavailableVisionModel())
    assert report['photoStatuses'] == {'AI_UNAVAILABLE': 30}
    assert report['NFR-751']['highFields'] == 0 and report['text']['highFields'] == 0
