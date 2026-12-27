# 🐟 Fish Disease Classification using Deep Learning

<p align="center">
  <img src="https://img.shields.io/badge/IEEE-Published%20(ICCIT%202025)-blue" />
  <img src="https://img.shields.io/badge/Python-3.10+-yellow" />
  <img src="https://img.shields.io/badge/Machine%20Learning-TFLite-green" />
  <img src="https://img.shields.io/badge/Deployment-Render-purple" />
  <img src="https://img.shields.io/badge/Framework-Flask-black" />
</p>

> A Flask web application that sorts fish photos into seven classes with TensorFlow Lite. A demo, not a tool for real diagnosis.

---

## 📌 Overview

**My role:** I trained the classification models for our IEEE ICCIT 2025 paper, as its second author. Later I built this web application around the model as a personal project.

You upload a photo of a fish. The app answers with one of seven classes: six disease groups or healthy.

* Upload fish images (10 MB and 25 megapixels at most)
* Get a prediction with class probabilities
* Track history and feedback

The model runs with **TensorFlow Lite**, because the demo server has little memory.

---

## 🏆 Research Publication

* **Title:** *Revolutionizing Aquatic Epidemiology: A Scalable Deep Learning Framework for Disease Detection and Enhancing Environmental Resilience*
* **Conference:** 2025 28th International Conference on Computer and Information Technology (ICCIT), IEEE
* **Status:** ✅ Published in IEEE Xplore
* **DOI:** [10.1109/ICCIT68739.2025.11491711](https://doi.org/10.1109/ICCIT68739.2025.11491711)
* **Paper:** [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/11491711)
* **My part:** I am second author of the paper, and I trained its classification models. Later I built and deployed this web application around the model as a personal project.

The app runs a model of the same type as in the paper (ResNet50 + EfficientNetV2 feature fusion). The web application is not part of the paper, and the paper does not evaluate it, so no accuracy figure is given here.

---

## ⚠️ Limitations

* The app is a demo. It has not been tested on fish farms.
* A result below 75% confidence is shown as "Unknown". A photo of something else can still get a class.
* Training code and a full evaluation are not in this repository yet.

---

## 🌐 Live Demo

🚀 [https://fish-disease.onrender.com](https://fish-disease.onrender.com)

---


## 📥 Sample Dataset

You can browse and download example images from this Kaggle dataset (download any image and try the app) or you can try with your own image:

https://www.kaggle.com/datasets/subirbiswas19/freshwater-fish-disease-aquaculture-in-south-asia

---

## 🧠 Model Contribution

* Trained by me in TensorFlow and Keras
* `Feature fusion` of **ResNet50 + EfficientNetV2**
* `Custom classification head`
* Converted from `.h5` → `.tflite`

### 🤗 Model Hosting

Model is hosted on Hugging Face and downloaded dynamically:
[https://huggingface.co/mahfujr403/Fusion-ResNet50-EfficientNetV2_model](https://huggingface.co/mahfujr403/Fusion-ResNet50-EfficientNetV2_model)


to clone model repository:  
`git clone https://huggingface.co/mahfujr403/Fusion-ResNet50-EfficientNetV2_model`


---

## ✨ Features

* User authentication (Login/Register)
* Role-based access (Admin/User)
* Image-based prediction
* Confidence score & probability breakdown
* Prediction history
* Feedback system
* Cloudinary storage + local fallback
* Lazy model loading

---

## 🔄 System Architecture

```
User → Flask → Preprocess → TFLite Model → Prediction → Database → UI
       ↓
   Hugging Face (Model Download)
```

---

## 🛠️ Tech Stack

* Flask
* TensorFlow Lite
* NumPy, Pillow
* Hugging Face Hub
* Cloudinary
* Render + Gunicorn

---

## 📂 Project Structure

```
app.py
aquadiag/
models/
scripts/
static/
templates/
```

---

## ⚙️ Setup

```bash
git clone https://github.com/mahfujr403/Aquatic-Epidemiology---Fish-Disease-Classification.git
cd Aquatic-Epidemiology---Fish-Disease-Classification
pip install -r requirements.txt
python app.py
```

---

## 🌱 Environment Variables

```
SECRET_KEY=
DATABASE_URL=
HF_MODEL_ID=
HF_MODEL_FILE=
CLOUDINARY_*
REQUEST_LOG=
```

`SECRET_KEY` signs login sessions. The live app does not start unless it is a private value of at least 32 characters. Create one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

"Live" means that `RENDER=true` (set by Render) or `APP_ENV=production`. On your own computer you can leave it empty. The app then uses a random key, and logins end at each restart.

The app saves one row for each page visit, with a shortened IP address. `REQUEST_LOG=0` switches this off.

## 🗄️ Database and demo admin

```bash
python create_db.py                        # create the tables
python -m scripts.seed_sample_feedback     # optional: labelled samples for the demo admin
```

The demo logins on the login pages are shared. Each visitor sees only the photos of their own visit. The demo admin is view-only and sees the samples and the feedback of its own visit. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` to a different address for the real admin.

## 🧪 Tests

```bash
python -m unittest discover -t . -s tests
```

---

## 📸 UI Screenshots

| Home                             | Prediction                          |
| -------------------------------- | ----------------------------------- |
| ![](./assets/screenshoots/home.png) | ![](./assets/screenshoots/predict.png) |

| Feedback                             | History                             |
| ---------------------------------- | ----------------------------------- |
| ![](./assets/screenshoots/feedback.png) | ![](./assets/screenshoots/history.png) |  

| Admin Panel                         |
| ---------------------------------- | 
| ![](./assets/screenshoots/admin.png) | 


---

## 🔮 Future Work

* Explainable AI
* Mobile integration
* Auto retraining

---

## 👨‍💻 Author

[**Md. Mahfujur Rahman**](https://www.linkedin.com/in/mahfujr403/)

---

## 📢 Note for Recruiters

* Model trained by the developer of this app, for a published paper
* Web application with accounts, prediction history and a feedback page
* Related paper published at IEEE ICCIT 2025
* Deployed as a public demo on Render
* TensorFlow Lite model for a server with little memory
