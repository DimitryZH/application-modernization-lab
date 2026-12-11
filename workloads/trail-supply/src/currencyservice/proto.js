// Copyright 2026 Trail Supply contributors. SPDX-License-Identifier: Apache-2.0
const { createRequire } = require("node:module");
const loader = require("@grpc/proto-loader");
// Use the loader's existing dependencies, including nested npm installations.
// protobufjs optional Long discovery can fail; longs:String alone then loses int64 bits.
const loaderRequire = createRequire(require.resolve("@grpc/proto-loader"));
const protobuf = loaderRequire("protobufjs");
protobuf.util.Long = loaderRequire("long");
protobuf.configure();
module.exports = loader;
