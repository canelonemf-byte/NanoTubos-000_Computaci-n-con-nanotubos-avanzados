# SPDX-License-Identifier: MIT
"""
Adaptador LoRA basado en Hugging Face PEFT (Apache 2.0) para AGs-Core / AGsGPT.
Autor: Lázaro López Paz (El Prat de Llobregat, Barcelona, España) - 2026
Licencia: MIT (usa APIs públicas de PyTorch y huggingface/peft bajo Apache 2.0).
"""


import torch


def attach_lora_adapter(
    model: torch.nn.Module,
    r: int = 16,
    lora_alpha: int = 32,
    target_modules: list[str] | None = None,
    lora_dropout: float = 0.05,
    use_rslora: bool = False,
):
    """
    Envuelve un modelo PyTorch/Transformers con adaptadores LoRA usando PEFT.
    Lanza ImportError explícito si peft no está instalado.
    """
    from peft import LoraConfig, TaskType, get_peft_model

    targets = target_modules or ["q_proj", "v_proj"]
    config = LoraConfig(
        r=r,
        lora_alpha=lora_alpha,
        target_modules=targets,
        lora_dropout=lora_dropout,
        bias="none",
        use_rslora=use_rslora,
        task_type=TaskType.CAUSAL_LM,
    )
    peft_model = get_peft_model(model, config)
    return peft_model
