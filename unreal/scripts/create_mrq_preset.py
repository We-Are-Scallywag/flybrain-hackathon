"""Create and save a MoviePipelinePrimaryConfig preset at /Game/MRQ/MP_Preset.

Used by the command-line MRQ render:

    UnrealEditor-Cmd.exe <project> <map> -game \
        -MoviePipelineLocalExecutorClass=/Script/MovieRenderPipelineCore.MoviePipelineInProcessExecutor \
        -MoviePipelineClass=/Script/MovieRenderPipelineCore.MoviePipeline \
        -LevelSequence=/Game/Sequences/connectome.connectome \
        -MoviePipelineConfig=/Game/MRQ/MP_Preset.MP_Preset
"""

from __future__ import annotations

import unreal  # type: ignore[import-not-found]

PRESET_DIR = "/Game/MRQ"
PRESET_NAME = "MP_Preset"
RES = (1280, 720)
FPS = 30


def log(msg: str) -> None:
    unreal.log(f"[flynose-preset] {msg}")


def main() -> None:
    unreal.EditorAssetLibrary.make_directory(PRESET_DIR)
    pkg = f"{PRESET_DIR}/{PRESET_NAME}"
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        unreal.EditorAssetLibrary.delete_asset(pkg)

    preset: unreal.MoviePipelinePrimaryConfig = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name=PRESET_NAME, package_path=PRESET_DIR,
        asset_class=unreal.MoviePipelinePrimaryConfig,
        factory=unreal.MoviePipelinePrimaryConfigFactory(),
    )

    out = preset.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.set_editor_property("output_directory",
                            unreal.DirectoryPath("{project_dir}/../renders/{sequence_name}_frames"))
    out.set_editor_property("output_resolution", unreal.IntPoint(*RES))
    out.set_editor_property("file_name_format", "{sequence_name}.{frame_number}")
    out.set_editor_property("output_frame_rate", unreal.FrameRate(FPS, 1))
    out.set_editor_property("override_existing_output", True)

    preset.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    preset.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    preset.initialize_transient_settings()

    unreal.EditorAssetLibrary.save_asset(pkg)
    log(f"saved preset {pkg}")


main()
