import phpserialize


def deserialize_php_array(php_string):
    try:
        deserialized_data = phpserialize.loads(
            php_string.encode('utf-8'), decode_strings=True)
        return deserialized_data
    except Exception as e:
        print(f"Error during php deserializing: {e}")
        return None
