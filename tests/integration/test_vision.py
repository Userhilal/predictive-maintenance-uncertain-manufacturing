import io

import pytest

from src.integration.vision import Vision, prepare_image


def fixture_png():
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (8, 12), "#35505e").save(buffer, "PNG")
    return buffer.getvalue()


def test_preview_strips_container_and_validates_mime():
    original = fixture_png()
    preview, info = prepare_image(original, "image/png")
    assert preview[:2] == b"\xff\xd8"
    assert (info["width"], info["height"]) == (8, 12)
    with pytest.raises(ValueError, match="MIME"):
        prepare_image(original, "image/jpeg")
    with pytest.raises(ValueError, match="décodée"):
        prepare_image(b"untrusted bytes", "image/png")


def test_permissions_apply_before_vision_provider_is_called():
    class Model:
        model = "software-fixture"

        def generate(self, messages):
            assert messages[0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
            return '{"visible":["Fixture."],"appearance":"INDETERMINATE","interpretation":"Fixture.","limitations":"Fixture."}'

    image = fixture_png()
    vision = Vision(model=Model(), allow_uploads=True)
    with pytest.raises(PermissionError, match="votre accord"):
        vision.upload(image, "image/png", analyze=True)
    result = vision.upload(image, "image/png", analyze=True, consent=True)
    assert result["status"] == "EXPLORATORY_ANALYSIS"
    vision.catalog_ids[result["provenance"]["sha256"]] = "fixture"
    with pytest.raises(PermissionError, match="image de référence"):
        vision.upload(image, "image/png", analyze=True, consent=True)


def test_authorized_reference_bank_respects_existing_encoder_batch_limit():
    import numpy as np
    from scripts.vision_authorized_similarity import batched_embeddings

    class FixtureEncoder:
        def images(self, images):
            assert 1 <= len(images) <= 8
            return np.asarray(images).reshape(-1, 1)

    assert batched_embeddings(FixtureEncoder(), list(range(33))).ravel().tolist() == list(range(33))
