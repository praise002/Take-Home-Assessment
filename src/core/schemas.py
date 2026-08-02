from typing import Generic, TypeVar

from pydantic import BaseModel

STATUS_SUCCESS = "success"

DataT = TypeVar("DataT")


class SuccessResponse(BaseModel, Generic[DataT]):
    status: str = STATUS_SUCCESS
    message: str
    data: DataT
