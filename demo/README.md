# Module 1 Streamlit demo

From the repository root, run `./demo/run.sh` and open http://127.0.0.1:5051.
The launcher uses `demo/.venv` when present, otherwise the active Python environment.
For a fresh environment, install with `python3 -m pip install -r demo/requirements.txt`.
Restart after editing the scripts, models or YAML.

Edit `demo/config.yaml` to tune demo thresholds, then restart Streamlit.
The demo loads its own analysis scripts from `demo/demo_pipeline/`. It shares
the trained model weights with Module 1. Production uses `Module_1/config.yaml`.

Choose a tab and upload a JPEG, PNG or WebP (up to 15 MB and 16 megapixels). Each tab keeps its own upload. Only the active tab segments its photo and runs the selected analysis. Final grade combines all three analyses on its own upload. The curvature tab walks through the five measurement steps. The colour tab shows combined HSV and CIELAB views alongside the classified surface. Each detected cucumber gets its own results. Try `Module_1/images/input_images/ripe.jpeg` for two cucumbers.

The demo defect function sets pixels outside the cleaned mask to black before YOLO inference. The model sees the original skin colours and texture. Only predicted defects inside the mask count towards the grade. The demo does not write uploads or results to the Module 1 output folders.
