"""Which LoRAs and IP-Adapter sheets a model can use.

A character's LoRA and sheet are made for one model family (the trained
LoRAs and SwarmUI's IP-Adapter presets are SDXL). Sent to another family
they don't help, and can hurt: Z-Image ignores an SDXL LoRA (its trigger
word is noise in the prompt), and for a sheet SwarmUI falls back to the
SD1.5 IP-Adapter, downloading it first; a failed download fails the
picture. So ``generation.generate`` sends a LoRA only to a model of its
family and a sheet only to an SDXL or SD1.5 model, and records each one it
leaves out (``lora-skipped`` / ``reference-skipped``).

Families come from SwarmUI's ``architecture`` metadata (``ListModels``),
looked up at most once a minute. Unknown on either side (SwarmUI
unreachable, a model it can't classify) means: send as before.
"""
import asyncio
import logging
import time
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)

# model families SwarmUI has IP-Adapter models for
IPADAPTER_FAMILIES = {"sdxl", "sd1"}
_TTL = 60.0
_cache: Optional[Tuple[float, "Architectures"]] = None
_lock = asyncio.Lock()


def family(architecture: Optional[str]) -> Optional[str]:
    """SwarmUI architecture id -> model family: "stable-diffusion-xl-v1-base"
    and "-v0_9-base" -> "sdxl", "stable-diffusion-v1/lora" -> "sd1", others
    their own id without the "/lora"-style suffix; None when unknown."""
    arch = str(architecture or "").strip().lower().split("/", 1)[0]
    if not arch:
        return None
    if arch.startswith("stable-diffusion-xl"):
        return "sdxl"
    if arch.startswith("stable-diffusion-v1"):
        return "sd1"
    if arch.startswith("stable-diffusion-v2"):
        return "sd2"
    return arch


def lora_fits(model_arch: Optional[str], lora_arch: Optional[str]) -> bool:
    m, l = family(model_arch), family(lora_arch)
    return m is None or l is None or m == l


def ipadapter_fits(model_arch: Optional[str]) -> bool:
    m = family(model_arch)
    return m is None or m in IPADAPTER_FAMILIES


def _key(name: Optional[str]) -> str:
    """"ZImage/z_image_turbo_bf16.safetensors" -> "zimage/z_image_turbo_bf16"."""
    n = str(name or "").strip().replace("\\", "/").lower()
    for ext in (".safetensors", ".ckpt", ".pt", ".pth", ".gguf", ".sft"):
        if n.endswith(ext):
            return n[:-len(ext)]
    return n


class Architectures:
    def __init__(self, models: Dict[str, str], loras: Dict[str, str]):
        self._models = {_key(k): v for k, v in models.items() if v}
        self._loras = {_key(k): v for k, v in loras.items() if v}

    def model(self, name: Optional[str]) -> Optional[str]:
        return self._models.get(_key(name)) if name else None

    def lora(self, name: Optional[str]) -> Optional[str]:
        return self._loras.get(_key(name)) if name else None


async def _fetch() -> Tuple[Dict[str, str], Dict[str, str]]:
    from .core.swarmui_client import swarm_client
    models = await swarm_client.list_models(subtype="Stable-Diffusion")
    loras = await swarm_client.list_models(subtype="LoRA")
    return ({m.get("name", ""): m.get("architecture", "") for m in models},
            {m.get("name", ""): m.get("architecture", "") for m in loras})


async def lookup() -> Architectures:
    """The installed models' and LoRAs' architectures (cached a minute; a
    failed lookup is cached too, as all-unknown)."""
    global _cache
    async with _lock:
        if _cache and time.monotonic() - _cache[0] < _TTL:
            return _cache[1]
        try:
            models, loras = await _fetch()
        except Exception as e:
            logger.info("model architecture lookup failed: %s", e)
            models, loras = {}, {}
        _cache = (time.monotonic(), Architectures(models, loras))
        return _cache[1]


def clear_cache() -> None:
    global _cache
    _cache = None
