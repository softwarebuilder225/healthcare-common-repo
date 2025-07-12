import enum

class PurposeType(enum.Enum):
    FINETUNING          = "finetuning"
    BENCHMARKING        = "benchmarking"

class ModelType(enum.Enum):
    BASE                = "base"
    FINETUNED           = "finetuned"