# 🐟 Fish Disease Classification using Deep Learning

<p align="center">
  <img src="https://img.shields.io/badge/IEEE-Published%20(ICCIT%202025)-blue" />
  <img src="https://img.shields.io/badge/Python-3.10+-yellow" />
  <img src="https://img.shields.io/badge/Machine%20Learning-TFLite-green" />
  <img src="https://img.shields.io/badge/Deployment-Render-purple" />
  <img src="https://img.shields.io/badge/Framework-Flask-black" />
</p>

> A production-ready, research-driven AI system for automated fish disease detection, optimized for low-resource environments.

---

## 📌 Overview

This project presents an end-to-end **Deep Learning-based Fish Disease Classification System** designed for real-world aquaculture applications.

* Upload fish images (10 MB and 25 megapixels at most)
* Get instant disease predictions
* Track history and feedback

The system is optimized for **low-memory cloud deployment** using **TFLite inference**.

---

## 🏆 Research Publication

* **Title:** *Revolutionizing Aquatic Epidemiology: A Scalable Deep Learning Framework for Disease Detection and Enhancing Environmental Resilience*
* **Conference:** 2025 28th International Conference on Computer and Information Technology (ICCIT), IEEE
* **Status:** ✅ Published in IEEE Xplore
* **DOI:** [10.1109/ICCIT68739.2025.11491711](https://doi.org/10.1109/ICCIT68739.2025.11491711)
* **Paper:** [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/11491711)

---

## 🌐 Live Demo

🚀 [https://fish-disease.onrender.com](https://fish-disease.onrender.com)

---


## 📥 Sample Dataset

You can browse and download example images from this Kaggle dataset (download any image and try the app) or you can try with your own image:

https://www.kaggle.com/datasets/subirbiswas19/freshwater-fish-disease-aquaculture-in-south-asia

---

## 🧠 Model Contribution

* Custom-trained deep learning model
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
```

`SECRET_KEY` signs login sessions. The live app does not start unless it is a private value of at least 32 characters. Create one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

"Live" means that `RENDER=true` (set by Render) or `APP_ENV=production`. On your own computer you can leave it empty. The app then uses a random key, and logins end at each restart.

## 🗄️ Database and demo admin

```bash
python create_db.py                        # create the tables
python -m scripts.seed_sample_feedback     # optional: labelled samples for the demo admin
```

The demo admin on the login page is view-only and sees demo and sample accounts only. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` to a different address for the real admin.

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

| Admin Pannel                         |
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

* End-to-end ML system
* IEEE accepted research
* Real deployment
* Resource-efficient design
