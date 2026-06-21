# WigglyWoosh ML Data Registry

This registry tracks candidate datasets and open-source model sources for the German Shepherd-focused POC. Do not download dataset artifacts into this repo unless the license and storage plan are explicitly approved.

## Priority Sources

| Priority | Dataset / Source | Modality | Labels / Signal | German Shepherd Relevance | License / Terms Check | POC Use |
|---|---|---|---|---|---|---|
| P0 | [DogSpeak Dataset](https://huggingface.co/datasets/ArlingtonCL2/DogSpeak_Dataset) | Audio | Bark sequences, breed metadata | Includes German Shepherd among five breeds | Verify Hugging Face dataset card before download | Primary Zooglossia audio baseline; breed-aware bark classification |
| P0 | [Barkopedia Challenge](https://uta-acl2.github.io/Barkopedia/) | Audio | Dog bark tasks for activity/environment/emotion-style labels | General canine, useful for intent proxy work | Verify challenge rules and redistribution terms | Secondary context/intent proxy evaluation |
| P1 | [AudioSet Dog ontology](https://research.google.com/audioset/ontology/dog_1.html) | Audio | Bark, yip, howl and related sound labels | General dog audio, not breed-specific | YouTube-derived; use metadata/embeddings carefully | Bark/no-bark pre-filter experiments |
| P1 | [Stanford Dogs](https://vision.stanford.edu/aditya86/StanfordDogs/) | Image | 120 dog breeds | Contains German Shepherd breed class via ImageNet-derived annotations | Research dataset; verify ImageNet terms | Breed recognition and German Shepherd image validation |
| P2 | [Roboflow German Shepherd](https://universe.roboflow.com/meca-nerdika-bveu9/german-shepherd-vzyfj) | Image / detection | Small German Shepherd object detection set | Direct but tiny | Verify Roboflow project license before use | Quick visual sanity set only |
| P0 | [Ultralytics Dog-Pose](https://docs.ultralytics.com/datasets/pose/dog-pose) | Image / pose | Dog keypoints | Multi-breed dog pose, not specifically German Shepherd | Verify dataset instructions and source terms | Practical YOLO pose baseline |
| P1 | [Animal-Pose Dataset](https://sites.google.com/view/animal-pose/) | Image / pose | Dog, cat, cow, horse, sheep keypoints | General dog pose | Verify dataset paper/site terms | Cross-check pose robustness |
| P1 | [DeepLabCut SuperAnimal](https://deeplabcut.github.io/DeepLabCut/docs/ModelZoo.html) | Model / pose | Pretrained quadruped keypoints | General quadruped transfer | Verify model license | Research-grade pose alternative |
| P0 | [Movement Sensor Dataset for Dog Behavior Classification](https://data.mendeley.com/datasets/vxhx934tbn) | IMU | Collar/harness accel + gyro, activities | General dog movement | Verify Mendeley license | Tag activity baseline |
| P1 | [Dog Posture Recognition IMU Dataset](https://data.mendeley.com/datasets/mpph6bmn7g/1) | IMU | Standing, sitting, lying, walking, body shake | Assistance dogs, not German Shepherd | Verify Mendeley license | Posture classifier baseline |
| P1 | [Resting HR/RR in Dogs](https://pmc.ncbi.nlm.nih.gov/articles/PMC12477687/) | Vitals reference | Resting heart and respiratory rates | Breed/reference context only | Open-access article; data availability must be checked | Baseline guardrails, not direct PPG training |
| P2 | [UWB Dog Vital Signs Dataset](https://www.nature.com/articles/s41597-024-02947-4) | Vitals / radar | Dog vital signs via UWB radar | General dog vitals, different sensor from Tag | Verify Scientific Data license/data portal terms | Reference only |

## Open-Source Model Candidates

| Priority | Model / Library | Modality | Why It Matters | POC Role |
|---|---|---|---|---|
| P0 | [Wav2Vec2-style bark transfer learning](https://arxiv.org/html/2404.18739v1) | Audio | Strong published direction for dog recognition, breed ID, and context grounding | DogSpeak feature extractor baseline |
| P0 | [AVES](https://github.com/earthspecies/aves) / [AVEX](https://github.com/earthspecies/avex) | Audio | Bioacoustic representation learning designed for animal vocalizations | Compare embeddings against Wav2Vec2 |
| P1 | [YAMNet](https://www.tensorflow.org/hub/tutorials/yamnet) | Audio | Lightweight AudioSet model with dog/bark event coverage | Bark/no-bark pre-filter |
| P0 | Ultralytics YOLO pose models with Dog-Pose | Vision / pose | Practical training path for dog keypoints | Hub pose baseline |
| P1 | [DeepLabCut](https://github.com/deeplabcut/deeplabcut) SuperAnimal | Vision / pose | Research-grade markerless animal pose | Alternative for higher-precision tracking |
| P1 | Random Forest / XGBoost / 1D CNN | IMU | Strong baseline family for wearable time-series | Tag activity model shortlist |

## German Shepherd POC Policy

- Treat DogSpeak as the first German Shepherd-relevant source because it explicitly includes the breed.
- Treat all non-German Shepherd datasets as transfer-learning or pretraining sources, not final validation.
- Final product claims require proprietary WigglyWoosh German Shepherd calibration data with owner-labeled context.
- Do not represent model outputs as diagnosis; dashboard language must stay at behavioral observation level.
