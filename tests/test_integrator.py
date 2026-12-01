"""Pruebas del orquestador de inferencia de la aplicación."""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from src import integrator


def _model_with_probabilities(probabilities):
    model = MagicMock()
    model.predict.return_value = np.array([probabilities])
    return model


@pytest.fixture(autouse=True)
def _stub_missing_dependencies():
    targets = [
        "src.integrator.read_img.load_image",
        "src.integrator.preprocess_img.preprocess_image",
        "src.integrator.load_model.get_model",
        "src.integrator.grad_cam.generate_gradcam",
    ]
    with ExitStack() as stack:
        for target in targets:
            stack.enter_context(patch(target, create=True))
        yield


def test_load_image_delegates_to_read_img():
    # Arrange
    array = np.zeros((2, 2, 3), dtype=np.uint8)

    # Act
    with patch("src.integrator.read_img.load_image", return_value=array) as load_image:
        result = integrator.load_image("scan.dcm")

    # Assert
    assert result[0] is array
    assert isinstance(result[1], Image.Image)
    load_image.assert_called_once_with("scan.dcm")


def test_load_image_returns_array_and_image_tuple():
    # Arrange
    array = np.zeros((2, 2, 3), dtype=np.uint8)

    # Act
    with patch("src.integrator.read_img.load_image", return_value=array):
        result = integrator.load_image("scan.dcm")

    # Assert
    assert isinstance(result, tuple)
    assert result[0] is array
    assert isinstance(result[1], Image.Image)


def test_load_image_propagates_read_error():
    # Arrange
    error = FileNotFoundError("missing file")

    # Act
    with (
        patch("src.integrator.read_img.load_image", side_effect=error),
        pytest.raises(FileNotFoundError, match="missing file"),
    ):
        integrator.load_image("missing.dcm")

    # Assert
    assert True


def test_predict_returns_bacteriana_class():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, heatmap = integrator.predict("array")

    # Assert
    assert label == "bacteriana"
    assert probability == pytest.approx(80.0)
    assert heatmap == "heatmap"


def test_predict_returns_viral_class():
    # Arrange
    model = _model_with_probabilities([0.1, 0.1, 0.8])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, heatmap = integrator.predict("array")

    # Assert
    assert label == "viral"
    assert probability == pytest.approx(80.0)
    assert heatmap == "heatmap"


def test_predict_returns_normal_class():
    # Arrange
    model = _model_with_probabilities([0.1, 0.8, 0.1])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, heatmap = integrator.predict("array")

    # Assert
    assert label == "normal"
    assert probability == pytest.approx(80.0)
    assert heatmap == "heatmap"


def test_predict_returns_unknown_class_label():
    # Arrange
    model = _model_with_probabilities([0.1, 0.1, 0.1, 0.7])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, heatmap = integrator.predict("array")

    # Assert
    assert label == "desconocida"
    assert probability == pytest.approx(70.0)
    assert heatmap == "heatmap"


def test_predict_probability_is_percentage():
    # Arrange
    model = _model_with_probabilities([0.25, 0.5, 0.25])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        _, probability, _ = integrator.predict("array")

    # Assert
    assert probability == pytest.approx(50.0)


def test_predict_calls_preprocess_image_with_array():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch(
            "src.integrator.preprocess_img.preprocess_image", return_value="batch"
        ) as preprocess,
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        integrator.predict("array")

    # Assert
    preprocess.assert_called_once_with("array")


def test_predict_calls_get_model_once():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model) as get_model,
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        integrator.predict("array")

    # Assert
    get_model.assert_called_once_with()


def test_predict_calls_model_predict_with_batch():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        integrator.predict("array")

    # Assert
    model.predict.assert_called_once_with("batch")


def test_predict_calls_generate_gradcam_with_batch_and_model():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch(
            "src.integrator.grad_cam.generate_gradcam", return_value="heatmap"
        ) as generate_gradcam,
    ):
        integrator.predict("array")

    # Assert
    generate_gradcam.assert_called_once_with("batch", model)


def test_predict_returns_gradcam_heatmap():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])
    heatmap = MagicMock()

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value=heatmap),
    ):
        result = integrator.predict("array")

    # Assert
    assert result[2] is heatmap


def test_predict_calls_dependencies_in_order():
    # Arrange
    calls = []
    model = MagicMock()
    model.predict.side_effect = lambda batch: (
        calls.append("predict") or np.array([[0.8, 0.1, 0.1]])
    )

    # Act
    with (
        patch(
            "src.integrator.preprocess_img.preprocess_image",
            side_effect=lambda array: calls.append("preprocess") or "batch",
        ),
        patch(
            "src.integrator.load_model.get_model",
            side_effect=lambda: calls.append("model") or model,
        ),
        patch(
            "src.integrator.grad_cam.generate_gradcam",
            side_effect=lambda array, model: calls.append("gradcam") or "heatmap",
        ),
    ):
        integrator.predict("array")

    # Assert
    assert calls == ["preprocess", "model", "predict", "gradcam"]


def test_predict_propagates_preprocess_error():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])

    # Act
    with (
        patch(
            "src.integrator.preprocess_img.preprocess_image",
            side_effect=ValueError("bad preprocess"),
        ),
        patch("src.integrator.load_model.get_model", return_value=model) as get_model,
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
        pytest.raises(ValueError, match="bad preprocess"),
    ):
        integrator.predict("array")

    # Assert
    get_model.assert_not_called()


def test_predict_propagates_model_error():
    # Arrange
    error = RuntimeError("model failure")

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", side_effect=error),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
        pytest.raises(RuntimeError, match="model failure"),
    ):
        integrator.predict("array")

    # Assert
    assert True


def test_predict_propagates_prediction_error():
    # Arrange
    model = MagicMock()
    model.predict.side_effect = RuntimeError("prediction failure")

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
        pytest.raises(RuntimeError, match="prediction failure"),
    ):
        integrator.predict("array")

    # Assert
    assert True


def test_predict_propagates_gradcam_error():
    # Arrange
    model = _model_with_probabilities([0.8, 0.1, 0.1])
    error = RuntimeError("gradcam failure")

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", side_effect=error),
        pytest.raises(RuntimeError, match="gradcam failure"),
    ):
        integrator.predict("array")

    # Assert
    assert True


def test_predict_uses_first_batch_row():
    # Arrange
    model = MagicMock()
    model.predict.return_value = np.array([[0.1, 0.2, 0.7], [0.9, 0.05, 0.05]])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, _ = integrator.predict("array")

    # Assert
    assert label == "viral"
    assert probability == pytest.approx(70.0)


def test_predict_handles_zero_probability():
    # Arrange
    model = _model_with_probabilities([0.0, 0.0, 0.0])

    # Act
    with (
        patch("src.integrator.preprocess_img.preprocess_image", return_value="batch"),
        patch("src.integrator.load_model.get_model", return_value=model),
        patch("src.integrator.grad_cam.generate_gradcam", return_value="heatmap"),
    ):
        label, probability, _ = integrator.predict("array")

    # Assert
    assert label == "bacteriana"
    assert probability == 0.0
