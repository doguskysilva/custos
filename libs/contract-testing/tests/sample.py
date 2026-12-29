# A small neutral provider: POST /orders takes an order and answers its state.
SAMPLE_DOCUMENT = {
    "openapi": "3.1.0",
    "info": {"title": "orders", "version": "0.1.0"},
    "paths": {
        "/orders": {
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/OrderIn"}
                        }
                    },
                    "required": True,
                },
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/OrderOut"}
                            }
                        },
                    }
                },
            }
        }
    },
    "components": {
        "schemas": {
            "OrderIn": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "integer", "title": "Order Id"},
                    "sku": {"type": "string", "title": "Sku"},
                },
                "required": ["order_id", "sku"],
                "title": "OrderIn",
            },
            "OrderOut": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "integer", "title": "Order Id"},
                    "state": {
                        "enum": ["open", "closed"],
                        "type": "string",
                        "title": "State",
                    },
                },
                "required": ["order_id", "state"],
                "title": "OrderOut",
            },
        }
    },
}

# What a consumer's response model would require: order_id and state.
CONSUMER_RESPONSE = {
    "type": "object",
    "properties": {
        "order_id": {"type": "integer", "title": "Order Id"},
        "state": {"enum": ["open", "closed"], "type": "string", "title": "State"},
    },
    "required": ["order_id", "state"],
    "title": "OrderOut",
}

SAMPLE_BODY = {"order_id": 7, "sku": "A-1"}


def response_schema(document: dict) -> dict:
    return document["components"]["schemas"]["OrderOut"]


def request_schema(document: dict) -> dict:
    return document["components"]["schemas"]["OrderIn"]
