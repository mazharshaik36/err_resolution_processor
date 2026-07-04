from sqlalchemy import text
from database.connection import engine



def fetch_pending():

    sql = """
      SELECT id, error_code, error_message, error_description, request_payload, retry_count, max_retries
       FROM api_error_resolution_queue
       WHERE status = 'PENDING' AND retry_count < max_retries
       ORDER BY created_at, id
       LIMIT 1
       FOR UPDATE SKIP LOCKED
    """

    with engine.begin() as connection:
        with connection.execute(text(sql)) as result:
            return result.mappings().first()



async def incrementRetry(id, emailSent=False, emailSentAt=None):

    """Increment retry_count for a row and optionally set email fields."""
    sql = """
      UPDATE api_error_resolution_queue
      SET retry_count = retry_count + 1, email_sent = :email_sent, email_sent_at = :email_sent_at
      WHERE id = :id
    """

    # Using a transaction to ensure the update is applied atomically.
    with engine.begin() as connection:
        connection.execute(
            text(sql),
            {"id": id, "email_sent": emailSent, "email_sent_at": emailSentAt},
        )


async def markResolved(id, resolutionText, rawResponse, emailSent=False, emailSentAt=None):
    """Mark a queue row as resolved, store resolution and LLM response, increment retry_count and set email fields."""
    sql = """
    UPDATE api_error_resolution_queue
    SET resolution = :resolution, status = 'RESOLUTION_PROVIDED', retry_count = retry_count + 1,
        llm_provider = 'gemini-2.5-flash', llm_response = :llm_response, email_sent = :email_sent,
        email_sent_at = :email_sent_at, resolved_at = NOW()
    WHERE id = :id
    """

    with engine.begin() as connection:
        connection.execute(
            text(sql),
            {
            "id": id,
            "resolution": resolutionText,
            "llm_response": rawResponse,
            "email_sent": emailSent,
            "email_sent_at": emailSentAt,
            },
        )

