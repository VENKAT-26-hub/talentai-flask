# TalentAI - Event-Driven Resume Screening

## 1. Components (Objective 1)
| Component | Role |
|---|---|
| Flask | Web app, routing, sessions, dashboards |
| PyPDF2 / python-docx | Text extraction from PDF / DOCX (TXT read directly) |
| Regex NLP (`parser.py`) | Name, email, phone, 24-skill vocabulary |
| Scoring (`scorer.py`) | Impact 35%, Brevity 20%, Style 20%, Soft skills 25% |
| RBAC | `admin` sees all candidates + CSV export; `user` sees own uploads only |
| SQLite | users, candidates, activity log (swap to RDS/PostgreSQL on AWS) |

## 2. Event flow (Objective 2)
Upload -> `upload` logged -> text extracted -> `extracted` logged -> parsed -> scored -> `scored` logged -> stored -> role-filtered dashboard.

```
Browser -> Nginx -> Gunicorn -> Flask -> extractor -> parser -> scorer -> SQLite (+activity log)
                                   \-> RBAC filter -> Dashboard / CSV (admin)
```
AWS mapping: EC2 (compute), S3 (resume storage), RDS (database), IAM (roles), CloudWatch (logs/monitoring), Security Groups + VPC (networking).

## 3. Run locally
```
pip install -r requirements.txt
python app.py        # http://127.0.0.1:5000 ; first registered account = HR admin
pytest -v            # accuracy, scoring, RBAC, response-time tests
```

## 4. Deploy on Ubuntu (Objective 6)
```
sudo apt update && sudo apt install -y python3-venv nginx
sudo cp -r . /opt/talentai && cd /opt/talentai
python3 -m venv venv && venv/bin/pip install -r requirements.txt
sudo cp deploy/talentai.service /etc/systemd/system/ && sudo systemctl enable --now talentai
sudo cp deploy/nginx.conf /etc/nginx/sites-available/talentai
sudo ln -s /etc/nginx/sites-available/talentai /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx
```
Production checklist: set a strong `SECRET_KEY`, enable HTTPS (certbot), open only ports 80/443 in the security group, back up the DB.

## 5. Evaluation notes (Objective 5)
Tests cover extraction accuracy, score bounds/ordering, access control (user blocked from export and others' data) and <2 s processing. Known limits: name detection assumes the name is in the first lines; 24-skill vocabulary is fixed; scoring is heuristic.
