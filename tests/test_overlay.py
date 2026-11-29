import numpy as np
import pytest
from PIL import Image

from src import ui
from src.overlay import HEATMAP_WEIGHT, OUTPUT_SIZE, compose_gradcam


def _grayscale_base(height=64, width=48):
    rng = np.random.default_rng(42)
    return rng.integers(0, 256, size=(height, width), dtype=np.uint8)


def _heatmap(size=512):
    rng = np.random.default_rng(7)
    return rng.random((size, size), dtype=np.float32)


def test_compose_returns_512_rgb_uint8():
    # Arrange
    base = _grayscale_base()

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert result.shape == (512, 512, 3)
    assert result.dtype == np.uint8


def test_compose_uses_configured_output_size():
    # Arrange
    base = _grayscale_base()

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert OUTPUT_SIZE == (512, 512)
    assert result.shape[:2] == OUTPUT_SIZE


def test_compose_accepts_grayscale_base():
    # Arrange
    base = _grayscale_base()

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert result.ndim == 3
    assert result.shape[2] == 3


def test_compose_accepts_rgb_base():
    # Arrange
    base = np.zeros((80, 60, 3), dtype=np.uint8)

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert result.shape == (512, 512, 3)


def test_compose_accepts_rgba_base():
    # Arrange
    base = np.zeros((80, 60, 4), dtype=np.uint8)

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert result.shape == (512, 512, 3)


def test_compose_accepts_pil_base():
    # Arrange
    base = Image.fromarray(_grayscale_base())

    # Act
    result = compose_gradcam(base, _heatmap())

    # Assert
    assert result.shape == (512, 512, 3)


def test_compose_accepts_single_channel_heatmap():
    # Arrange
    heat = _heatmap()[..., np.newaxis]

    # Act
    result = compose_gradcam(_grayscale_base(), heat)

    # Assert
    assert result.shape == (512, 512, 3)


def test_compose_resizes_small_heatmap():
    # Arrange
    heat = _heatmap(size=8)

    # Act
    result = compose_gradcam(_grayscale_base(), heat)

    # Assert
    assert result.shape == (512, 512, 3)


def test_compose_matches_desktop_composition_for_grayscale():
    # Arrange
    base = _grayscale_base()
    heat = _heatmap()

    # Act
    expected = ui.App._display_heatmap(None, base, heat)
    result = compose_gradcam(base, heat)

    # Assert
    assert np.array_equal(result, expected)


def test_compose_matches_desktop_composition_for_rgb():
    # Arrange
    base = np.zeros((120, 90, 3), dtype=np.uint8)
    base[..., 0] = 180
    base[..., 1] = 40
    heat = _heatmap()

    # Act
    expected = ui.App._display_heatmap(None, base, heat)
    result = compose_gradcam(base, heat)

    # Assert
    assert np.array_equal(result, expected)


def test_compose_highlights_heat_with_red_channel():
    # Arrange
    base = np.full((64, 64), 200, dtype=np.uint8)
    heat = np.ones((512, 512), dtype=np.float32)

    # Act
    result = compose_gradcam(base, heat)

    # Assert
    assert result[0, 0, 0] > result[0, 0, 1]
    assert result[0, 0, 0] > result[0, 0, 2]


def test_compose_weights_heatmap_and_base():
    # Arrange
    base = np.full((64, 64), 200, dtype=np.uint8)
    heat = np.ones((512, 512), dtype=np.float32)

    # Act
    result = compose_gradcam(base, heat)

    # Assert
    assert 0 < HEATMAP_WEIGHT < 1
    assert result[0, 0, 1] == pytest.approx(200 * (1 - HEATMAP_WEIGHT), abs=1)


def test_compose_treats_nan_heatmap_as_zero():
    # Arrange
    heat = _heatmap()
    heat[0, 0] = np.nan

    # Act
    result = compose_gradcam(_grayscale_base(), heat)

    # Assert
    assert np.isfinite(result).all()


def test_compose_clips_out_of_range_heatmap():
    # Arrange
    heat = np.full((512, 512), 5.0, dtype=np.float32)

    # Act
    result = compose_gradcam(_grayscale_base(), heat)

    # Assert
    assert result.dtype == np.uint8
    assert result.shape == (512, 512, 3)


def test_compose_raises_for_one_dimensional_base():
    # Arrange
    base = np.zeros(100, dtype=np.uint8)

    # Act
    with pytest.raises(ValueError, match="dimensiones"):
        compose_gradcam(base, _heatmap())

    # Assert
    assert base.ndim == 1


def test_compose_raises_for_two_channel_base():
    # Arrange
    base = np.zeros((32, 32, 2), dtype=np.uint8)

    # Act
    with pytest.raises(ValueError, match="canales"):
        compose_gradcam(base, _heatmap())

    # Assert
    assert base.shape[2] == 2


def test_compose_raises_for_three_dimensional_heatmap():
    # Arrange
    heat = np.zeros((512, 512, 3), dtype=np.float32)

    # Act
    with pytest.raises(ValueError, match="2D"):
        compose_gradcam(_grayscale_base(), heat)

    # Assert
    assert heat.ndim == 3
