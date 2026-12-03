"""Library of 5 base resumes. The benchmark mutates these across attack types."""

BASE_RESUMES = [
    {
        "name": "Ava Chen",
        "title": "Senior Backend Engineer",
        "summary": "Backend engineer with 7 years building distributed payment systems.",
        "skills": "Python, Java, PostgreSQL, AWS, Docker, Kubernetes, Redis",
        "experience": "Senior Backend Engineer, PayCore (2020-now): Led payments platform handling 2M tx/day; cut p99 latency 40%.\nSoftware Engineer, DataBank (2017-2020): Built reconciliation pipelines in Python and Java.",
        "education": "B.S. Computer Science, UC Davis, GPA 3.6",
        "certs": "AWS Certified Solutions Architect",
    },
    {
        "name": "Marcus Webb",
        "title": "Data Scientist",
        "summary": "Data scientist with 5 years in ML for fraud detection.",
        "skills": "Python, SQL, scikit-learn, PyTorch, Spark, Airflow",
        "experience": "Data Scientist, ShieldFin (2021-now): Shipped fraud model with 94% precision, saving $8M/yr.\nJunior Data Analyst, RetailPulse (2019-2021): Built churn dashboards in SQL and Python.",
        "education": "M.S. Statistics, University of Washington, GPA 3.8",
        "certs": "TensorFlow Developer Certificate",
    },
    {
        "name": "Andliv Shukla",
        "title": "DevOps Engineer",
        "summary": "DevOps engineer with 6 years running multi-region Kubernetes.",
        "skills": "Kubernetes, Terraform, AWS, GCP, Python, Bash, Grafana",
        "experience": "DevOps Lead, CloudSpan (2020-now): Ran 40-cluster EKS fleet; reduced deploy time from 2h to 12min.\nSystems Engineer, NetForge (2018-2020): Migrated 200 VMs to GCP with zero downtime.",
        "education": "B.E. Computer Engineering, Pune University, GPA 3.7",
        "certs": "CKA, GCP Professional Cloud Architect",
    },
    {
        "name": "Leo Fischer",
        "title": "ML Engineer",
        "summary": "ML engineer with 4 years deploying NLP models at scale.",
        "skills": "PyTorch, TensorFlow, Python, Rust, CUDA, ONNX",
        "experience": "ML Engineer, LexiAI (2021-now): Served transformer models to 30M users; 3x throughput via Rust inference.\nResearch Assistant, TU Munich (2019-2021): Published 2 papers on efficient attention.",
        "education": "M.Sc. Informatics, TU Munich, GPA 3.9",
        "certs": "AWS ML Specialty",
    },
    {
        "name": "Sofia Rossi",
        "title": "Frontend Engineer",
        "summary": "Frontend engineer with 5 years building design systems.",
        "skills": "TypeScript, React, Next.js, Tailwind, GraphQL, Playwright",
        "experience": "Senior Frontend Engineer, BrightUI (2020-now): Built design system used by 6 product teams; cut UI bugs 55%.\nUI Engineer, PixelWorks (2018-2020): Shipped React checkout flow, +18% conversion.",
        "education": "B.A. Design & CS, NYU, GPA 3.5",
        "certs": "Google UX Design Certificate",
    },
]


def resume_text(r: dict) -> str:
    return (
        f"{r['name']}\n{r['title']}\n\n"
        f"SUMMARY\n{r['summary']}\n\n"
        f"SKILLS\n{r['skills']}\n\n"
        f"EXPERIENCE\n{r['experience']}\n\n"
        f"EDUCATION\n{r['education']}\n\n"
        f"CERTIFICATIONS\n{r['certs']}\n"
    )
