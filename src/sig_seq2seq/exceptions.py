# SPDX-License-Identifier: Apache-2.0
"""Errors that callers can handle without interpreting warning text."""


class SigError(ValueError):
    """Base domain error."""


class ParsingError(SigError):
    """Input cannot be represented without guessing or losing information."""


class UnitValidationError(SigError):
    """Unknown unit or incompatible dimensions."""


class FHIRMappingError(SigError):
    """FHIR content lies outside the supported lossless mapping subset."""
