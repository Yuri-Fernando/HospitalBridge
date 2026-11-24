"""Optional PySpark / Databricks job. Requires PySpark or a Databricks cluster.

Input produced by scripts/export_medallion.py. Never promote raw patient identifiers.
Databricks adaptation: change paths to Unity Catalog volumes and Delta destinations.
"""
import argparse
from pyspark.sql import SparkSession, functions as F


def run(input_dir: str, output_dir: str):
    spark = SparkSession.builder.appName("HospitalBridge-Medallion").getOrCreate()
    bronze = spark.read.json(f"{input_dir}/bronze_jobs.ndjson")
    bronze.write.mode("overwrite").parquet(f"{output_dir}/bronze/jobs")
    silver = spark.read.json(f"{input_dir}/silver_fhir.ndjson")
    silver = silver.filter(F.col("resource_type").isin("Patient", "Encounter", "Condition", "Observation"))
    silver.write.mode("overwrite").parquet(f"{output_dir}/silver/resources")
    encounters = silver.where(F.col("resource_type") == "Encounter")
    gold = encounters.select(F.to_date(F.col("payload.period.start")).alias("day"),
                             F.col("source"), F.col("payload.class.code").alias("encounter_class"))
    gold = gold.groupBy("day", "source", "encounter_class").count()
    gold.write.mode("overwrite").parquet(f"{output_dir}/gold/encounters_daily")
    print("Jobs:", bronze.count(), "Resources:", silver.count(), "Groups:", gold.count())
    spark.stop()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="exports")
    p.add_argument("--output", default="lakehouse")
    args = p.parse_args()
    run(args.input, args.output)
