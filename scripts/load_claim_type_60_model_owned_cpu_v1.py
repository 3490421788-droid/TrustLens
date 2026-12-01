"""No callable real format decode or model constructor is implemented."""

from __future__ import annotations

if __package__:
    from . import claim_type_60_model_owned_gate_v1 as gate
else:
    import claim_type_60_model_owned_gate_v1 as gate

CONTRACT_RAW_IDENTITY = (
    9636,
    "b3ee11b8e3e6a1593850e7db9eed7c242cb0cd6a10211f94cbe1c927e093c973",
)
GATE_RAW_IDENTITY = (
    1058,
    "2b898b1e7223409e82cd901877c5801106a017481e53a3422e8a58ea5d1b41f4",
)
READER_RAW_IDENTITY = (
    985,
    "0882f23bbc8403eaebfd1a3fcc2ac53694d00b80d25fdfd560fe7db6cdeaa2fa",
)


def load_model_owned_cpu(owned=None, /, *, permit=None):
    gate.require_model_load_authorized()


def load_synthetic_model_owned(owned, /, *, decoder, chain_bytes):
    from . import claim_type_60_model_owned_contract_v1 as c

    c.mapping(
        chain_bytes,
        {
            "contract": CONTRACT_RAW_IDENTITY,
            "gate": GATE_RAW_IDENTITY,
            "reader": READER_RAW_IDENTITY,
        },
        "P4_LOADER_CHAIN_RAW",
    )
    c.validate_owned(owned)
    if type(decoder) is not c.FakeDecoder:
        c.fail("P4_DECODER_TYPE")
    if type(decoder.events) is not list or decoder.events:
        c.fail("P4_DECODER_FRESH")
    if decoder.fail_member is not None and (
        type(decoder.fail_member) is not str or decoder.fail_member not in c.MODEL_NAMES
    ):
        c.fail("P4_DECODER_FAILURE_TYPE")
    # Every member identity is validated above before the first fake decode.
    for name in c.MODEL_NAMES:
        decoder.decode(name, owned.members[name])
    return c.FakeLoadedModel(
        c.MODEL_NAMES,
        tuple((name, owned.member_identities[name]) for name in c.MODEL_NAMES),
    )


def main(argv=None):
    return gate.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
