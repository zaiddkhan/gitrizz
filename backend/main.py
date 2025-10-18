from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from controllers.oauth_controllers import router as oauth_router
app = FastAPI()

app.include_router(oauth_router,prefix="/github")
origins = [
    "http://localhost",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)