"""Validate manifest.ini exactly the way NVDA does.

configspec, validator and the version-range constraint are copied from
nvaccess/nvda source/addonHandler/__init__.py (AddonManifest).
"""
import io
import sys

from configobj import ConfigObj
from configobj.validate import Validator, ValidateError

CONFIGSPEC = """
# NVDA Add-on Manifest configuration specification
# Add-on unique name
# Suggested convention is lowerCamelCase.
name = string()

# short summary (label) of the add-on to show to users.
summary = string()

# Long description with further information and instructions
description = string(default=None)

# Name of the author or entity that created the add-on
author = string()

# Version of the add-on.
# Suggested convention is.. format.
version = string()

# Changelog for the add-on version.
# Document changes between the previous and the current versions.
changelog = string(default=None)

# The minimum required NVDA version for this add-on to work correctly.
# Should be less than or equal to lastTestedNVDAVersion
minimumNVDAVersion = apiVersion(default="0.0.0")

# Must be greater than or equal to minimumNVDAVersion
lastTestedNVDAVersion = apiVersion(default="0.0.0")

# URL for more information about the add-on, e.g. a homepage.
# Should begin with https://
url = string(default=None)

# Name of default documentation file for the add-on.
docFileName = string(default=None)

# Custom braille tables
[brailleTables]
 # The key is the table file name (not the full path)
 [[__many__]]
 displayName = string()
 contracted = boolean(default=false)
 input = boolean(default=true)
 output = boolean(default=true)

# Symbol Pronunciation
[symbolDictionaries]
 # The key is the dictionary file name (not the full path)
 [[__many__]]
 displayName = string()
 mandatory = boolean(default=false)

# Speech Dictionaries
[speechDictionaries]
 # The key is the dictionary file name (not the full path)
 [[__many__]]
 displayName = string()
 mandatory = boolean(default=false)
"""


def get_api_version_tuple(version):
    try:
        t = tuple(int(i) for i in version.split("."))
    except ValueError:
        raise ValueError("%r is not a valid API version" % (version,))
    if len(t) == 2:
        t = t + (0,)
    if len(t) != 3:
        raise ValueError("%r is not a valid API version" % (version,))
    return t


def validate_api_version(value):
    if not value or value == "None":
        return (0, 0, 0)
    if not isinstance(value, str):
        raise ValidateError('Expected an apiVersion in the form of a string. EG "2019.1.0"')
    try:
        return get_api_version_tuple(value)
    except ValueError as e:
        raise ValidateError(str(e))


def check(path):
    with open(path, "rb") as f:
        manifest = ConfigObj(f, configspec=ConfigObj(io.StringIO(CONFIGSPEC)),
                             encoding="utf-8", default_encoding="utf-8")
    result = manifest.validate(Validator({"apiVersion": validate_api_version}),
                               copy=True, preserve_errors=True)
    ok = True
    if result is not True:
        ok = False
        print("VALIDATION ERRORS:", result)
    mn = manifest.get("minimumNVDAVersion")
    mx = manifest.get("lastTestedNVDAVersion")
    if mn is not None and mx is not None and tuple(mn) > tuple(mx):
        ok = False
        print("CONSTRAINT FAILED: minimumNVDAVersion %s > lastTestedNVDAVersion %s" % (mn, mx))
    print("fields:", sorted(manifest.keys()))
    print("minimumNVDAVersion:", mn, "lastTestedNVDAVersion:", mx)
    print("RESULT:", "OK" if ok else "FAILED")
    return ok, manifest


if __name__ == "__main__":
    ok, manifest = check(sys.argv[1] if len(sys.argv) > 1 else "addon/manifest.ini")
    sys.exit(0 if ok else 1)
