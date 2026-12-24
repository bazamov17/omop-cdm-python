"""Validate a synthetic OMOP record."""
from omop_cdm import CDM, get_model

Person = get_model("person", version="5.5")

person = Person(person_id=1, gender_concept_id=8507, year_of_birth=1980,
                race_concept_id=0, ethnicity_concept_id=0)
print(CDM(version="5.5").validate("person", [person.model_dump()]))
