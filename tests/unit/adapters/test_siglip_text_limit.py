"""用离线微型 SigLIP 验证真实文本塔的长度边界，不下载任何权重。"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest
from PIL import Image

from src.adapters.xmodal import SiglipSimilarityBackend
from src.schemas.case import CaseImage


@pytest.mark.parametrize("content_tokens", [8, 63, 64, 113])
def test_siglip_text_stays_within_real_model_capacity(content_tokens: int) -> None:
    pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    tokenizers = pytest.importorskip("tokenizers")

    vocabulary = {"<pad>": 0, "<unk>": 1, "</s>": 2, "护": 3}
    tokenizer_core = tokenizers.Tokenizer(
        tokenizers.models.WordLevel(vocabulary, unk_token="<unk>")
    )
    tokenizer_core.pre_tokenizer = tokenizers.pre_tokenizers.Split(
        pattern="", behavior="isolated"
    )
    tokenizer_core.post_processor = tokenizers.processors.TemplateProcessing(
        single="$A </s>", special_tokens=[("</s>", 2)]
    )
    tokenizer = transformers.PreTrainedTokenizerFast(
        tokenizer_object=tokenizer_core,
        pad_token="<pad>",
        unk_token="<unk>",
        eos_token="</s>",
        model_max_length=10**30,
    )
    processor = transformers.SiglipProcessor(
        image_processor=transformers.SiglipImageProcessor(
            size={"height": 8, "width": 8}
        ),
        tokenizer=tokenizer,
    )
    config = transformers.SiglipConfig(
        text_config={
            "vocab_size": 4,
            "hidden_size": 8,
            "intermediate_size": 16,
            "num_hidden_layers": 1,
            "num_attention_heads": 2,
            "max_position_embeddings": 64,
            "bos_token_id": None,
            "eos_token_id": 2,
            "pad_token_id": 0,
        },
        vision_config={
            "hidden_size": 8,
            "intermediate_size": 16,
            "num_hidden_layers": 1,
            "num_attention_heads": 2,
            "image_size": 8,
            "patch_size": 4,
        },
    )
    backend = SiglipSimilarityBackend(Path("unused-offline-test"), device="cpu")
    backend._model = transformers.SiglipModel(config).eval()
    backend._processor = processor
    payload = io.BytesIO()
    Image.new("RGB", (8, 8), (120, 100, 90)).save(payload, format="PNG")
    raw = payload.getvalue()
    image = CaseImage(
        image_id="image_limit",
        path="test.png",
        role="image",
        sha256=hashlib.sha256(raw).hexdigest(),
    )

    try:
        result = backend.analyze("护" * content_tokens, ((image, raw),))
        assert len(result.text_image) == 1
        assert -1.0 <= result.text_image[0].cosine_similarity <= 1.0
        assert backend.audit_metadata["original_token_count"] == content_tokens + 1
        assert backend.audit_metadata["encoded_token_count"] == min(
            content_tokens + 1, 64
        )
        assert backend.audit_metadata["text_truncated"] is (content_tokens + 1 > 64)
    finally:
        backend.close()
