import Foundation
import CryptoKit

// Verify Web Crypto P-256 signatures. Only public data crosses this boundary.
let fields = FileHandle.standardInput.readDataToEndOfFile().split(separator: 10)
guard fields.count == 3,
      let key = Data(base64Encoded: Data(fields[0])),
      let signature = Data(base64Encoded: Data(fields[1])),
      let message = Data(base64Encoded: Data(fields[2])),
      let publicKey = try? P256.Signing.PublicKey(x963Representation: key),
      let sig = try? P256.Signing.ECDSASignature(rawRepresentation: signature),
      publicKey.isValidSignature(sig, for: message)
else { exit(1) }
