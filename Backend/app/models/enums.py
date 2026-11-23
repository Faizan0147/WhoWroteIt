"""PostgreSQL enum types from docs/design/erd.dbml. Values match app/schemas/common.py."""
from sqlalchemy.dialects.postgresql import ENUM

# create_type=False: the migrations create and drop these types explicitly
role_t = ENUM("Student", "Instructor", "Admin", name="role_t", create_type=False)
language_t = ENUM("Python", name="language_t", create_type=False)
status_t = ENUM("Pending", "Processed", "Needs_Review", "Reviewed", name="status_t", create_type=False)
verdict_t = ENUM("Human", "AI_Generated", "Needs_Review", name="verdict_t", create_type=False)
label_t = ENUM("Human", "AI_Generated", name="label_t", create_type=False)
action_t = ENUM("Override", "Escalate", "Accept", name="action_t", create_type=False)
dataset_t = ENUM("Whodunit", "DROID", "Other", name="dataset_t", create_type=False)
split_t = ENUM("Train", "Validation", "Test", "Domain_Shift_Test", name="split_t", create_type=False)
