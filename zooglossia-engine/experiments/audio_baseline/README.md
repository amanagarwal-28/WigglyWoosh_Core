# Zooglossia Audio Baseline Experiment

Goal: create a German Shepherd-aware audio baseline before training any production Zooglossia model.

## Phase 1: Dataset Intake

1. Verify DogSpeak license and access terms on Hugging Face.
2. Download DogSpeak outside the git repo into an ignored local data directory.
3. Build a manifest with columns:
   - `sample_id`
   - `path`
   - `breed`
   - `dog_id`
   - `label`
   - `duration_s`
   - `source_dataset`
4. Filter and report the German Shepherd subset count.

## Phase 2: Baselines

1. Bark/no-bark pre-filter:
   - YAMNet embeddings or logits.
   - Metric: precision/recall on dog vocalization detection.
2. Breed-aware bark classification:
   - Wav2Vec2-style embeddings with a shallow classifier.
   - AVES/AVEX embeddings with the same classifier.
   - Metric: macro F1 and German Shepherd class F1.
3. Intent proxy experiment:
   - Use Barkopedia-style labels when available.
   - Do not claim real intent decoding until owner-labeled WigglyWoosh data exists.

## Phase 3: POC Integration

The current simulator emits:

```json
{
  "modelName": "zooglossia-sim-audio",
  "modelVersion": "0.1.0",
  "datasetSource": "DogSpeak_Dataset",
  "species": "dog",
  "breed": "German Shepherd"
}
```

Replace the simulator model metadata only after a real baseline has:

- documented dataset license,
- benchmark row in `datasets/registry/benchmark-template.csv`,
- reproducible training/evaluation command,
- confusion matrix for German Shepherd examples.

## Non-Goals

- No medical diagnosis.
- No raw audio upload to the product backend by default.
- No dataset binaries committed to git.
