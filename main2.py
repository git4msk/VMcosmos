from fastapi import FastAPI, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from dotenv import load_dotenv
import os
import csv

load_dotenv()

CONN_STRING = os.getenv("COSMOS_CONN_STRING")
DB_NAME = os.getenv("DB_NAME")
COLL_NAME = os.getenv("COLLECTION")

app = FastAPI()

client = AsyncIOMotorClient(
    CONN_STRING,
    tls=True,
    tlsAllowInvalidCertificates=True
)

db = client[DB_NAME]
collection = db[COLL_NAME]


# Convert ObjectId → string
def fix_id(doc):
    doc["id"] = str(doc["_id"])
    del doc["_id"]
    return doc


@app.get("/")
async def root():
    return {"message": "Cosmos App running"}


# Insert product
@app.post("/products")
async def create_product(product: dict):
    result = await collection.insert_one(product)
    return {"id": str(result.inserted_id)}


# Read all products
@app.get("/products")
async def read_products():
    cursor = await collection.find().to_list(500)
    return [fix_id(p) for p in cursor]


# Read a specific product
@app.get("/products/{id}")
async def get_product(id: str):
    product = await collection.find_one({"_id": ObjectId(id)})
    if not product:
        raise HTTPException(404, "Product not Found")
    return fix_id(product)


# Update a product
@app.put("/products/{id}")
async def update_product(id: str, data: dict):
    result = await collection.update_one(
        {"_id": ObjectId(id)},
        {"$set": data}
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Product not Found")
    return {"message": "Updated"}


# Delete a product
@app.delete("/products/{id}")
async def delete_product(id: str):
    result = await collection.delete_one({"_id": ObjectId(id)})
    if result.deleted_count == 0:
        raise HTTPException(404, "Product not Found")
    return {"message": "Deleted Successfully"}


# --- CSV LOADING LOGIC --- #

CSV_FILE = "/mnt/data/products.csv"   # the file you uploaded


async def load_csv_data():
    if not os.path.exists(CSV_FILE):
        print("CSV file not found:", CSV_FILE)
        return

    products = []
    with open(CSV_FILE, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            products.append(row)

    if products:
        await collection.insert_many(products)
        print(f"Inserted {len(products)} products from CSV")
    else:
        print("CSV is empty, nothing to insert")


# Load CSV automatically on startup
@app.on_event("startup")
async def startup_event():
    await load_csv_data()


# Optional: manual CSV load endpoint
@app.post("/load-csv")
async def load_csv_endpoint():
    await load_csv_data()
    return {"message": "CSV data processed"}
