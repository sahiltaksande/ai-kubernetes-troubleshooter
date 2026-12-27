from dataclasses import dataclass


@dataclass(frozen=True)
class ChunkingSettings:

    max_chunk_chars: int = 1800

    def __post_init__(self):

        if (
            type(self.max_chunk_chars) is not int
            or self.max_chunk_chars < 200
            or self.max_chunk_chars > 10000
        ):
            raise ValueError(
                "max_chunk_chars must be between "
                "200 and 10000."
            )


chunking_settings = ChunkingSettings()
