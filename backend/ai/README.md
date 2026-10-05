AI Severity Model

The helpdesk uses a local NLP classifier to recommend ticket severity.

Model:
- TF-IDF text features
- Logistic Regression classifier
- Four severity classes: Low, Medium, High, Critical
- Input: ticket title + ticket description
- Local inference through Python
- Confidence score from predict_proba()

Security safety rules can raise a prediction when the ticket contains strong indicators of a serious security or availability incident. They never lower a prediction.

Dataset:
The initial training dataset is the public Customer Support Ticket Dataset by suraj520, downloaded from Kaggle.

Keep the raw CSV local at backend/ai/data/customer_support_tickets.csv and do not commit it to GitHub.

Expected columns are equivalent to:
- Ticket Subject
- Ticket Description
- Ticket Priority

The training script removes URLs, email addresses and ticket identifiers before training.

Train from the backend directory with:
python ai/train_severity_model.py

The trained model is written to backend/ai/models/severity_model.joblib and the evaluation report to backend/ai/models/training_report.json.

Evaluation numbers are dataset-specific prototype measurements, not guarantees of production accuracy.
