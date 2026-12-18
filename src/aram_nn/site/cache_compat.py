"""Exact v1 cache identities for the storage-only change following 7b60516d0b.

Only these full SHA-256 digests (all registered fold sources included) have
identical counter semantics. Both LF and Windows CRLF checkouts are covered.
A future code edit automatically misses. Remove after the next fold revision.
"""
_EQUIVALENT = {
    "04e1f909b4c274fe2a1b33beb9e548222077ddb523a65a4dd4fe3dc53934b970":
        "dedbf1b08ac13bd31abbaa255a4903c846f2e6f695acb7ef9fa20f94315fde9d",
    "4cd910c543f3f3b92e6e88df27110762d5ea19a0eb294d4638146e53308463e9":
        "d1c843e47d837063638100a6d027d93ee9694a336443ae8eb2e178e9417efd8d",
    "5d0c94bb51ea62bf1fd9b04c7f3136e4b0cdc9ad2f254745c95cf3a9ab55bc2f":
        "4f28442b50957486abb117a2f53c5e2727f8fba0d2ae7d8a676494e7a93c7073",
    "c7d682b9bc5a35de2090411002fecf09423e105085a6c7f18a80bbf4ee1167e2":
        "f626aac6161841ad163c821637b9ee0f0def7e06beccabb510ff8f4ab557c19f",
}


def compatible_digest(value: str) -> str:
    return _EQUIVALENT.get(value, value)
