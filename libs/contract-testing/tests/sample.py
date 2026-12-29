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


# A neutral AsyncAPI 3.0 provider: channel order.placed carries one message.
ASYNC_SAMPLE = {
    "asyncapi": "3.0.0",
    "channels": {
        "order.placed": {
            "address": "order.placed",
            "messages": {
                "Message": {"$ref": "#/components/messages/order.placed:Message"}
            },
        }
    },
    "components": {
        "messages": {
            "order.placed:Message": {
                "title": "order.placed:Message",
                "payload": {"$ref": "#/components/schemas/OrderPlaced"},
            }
        },
        "schemas": {
            "OrderPlaced": {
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
                "title": "OrderPlaced",
            }
        },
    },
}

# What a consumer's message model requires: order_id and state.
CONSUMER_MESSAGE = {
    "type": "object",
    "properties": {
        "order_id": {"type": "integer", "title": "Order Id"},
        "state": {"enum": ["open", "closed"], "type": "string", "title": "State"},
    },
    "required": ["order_id", "state"],
    "title": "OrderPlaced",
}


def payload_schema(document: dict) -> dict:
    return document["components"]["schemas"]["OrderPlaced"]
