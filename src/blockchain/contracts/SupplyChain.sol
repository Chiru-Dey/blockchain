// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract SupplyChain {
    struct ProductRecord {
        bytes32 dataHash;
        address manufacturer;
        bool exists;
    }

    mapping(bytes32 => ProductRecord) private products;

    event ProductRegistered(bytes32 indexed productId, bytes32 dataHash, address manufacturer);

    function registerProduct(bytes32 productId, bytes32 dataHash) external {
        require(!products[productId].exists, "Product already registered");
        products[productId] = ProductRecord({
            dataHash: dataHash,
            manufacturer: msg.sender,
            exists: true
        });
        emit ProductRegistered(productId, dataHash, msg.sender);
    }

    function getProductHash(bytes32 productId) external view returns (bytes32) {
        require(products[productId].exists, "Product not found");
        return products[productId].dataHash;
    }
}

// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract SupplyChain {
    struct ProductRecord {
        bytes32 dataHash;
        address manufacturer;
        bool exists;
    }

    mapping(bytes32 => ProductRecord) private products;
    mapping(bytes32 => bytes32[]) private custodyEvents; // productId => eventHashes

    event ProductRegistered(bytes32 indexed productId, bytes32 dataHash, address manufacturer);
    event CustodyEventRecorded(bytes32 indexed productId, bytes32 eventHash, address actor);

    function registerProduct(bytes32 productId, bytes32 dataHash) external {
        require(!products[productId].exists, "Product already registered");
        products[productId] = ProductRecord({
            dataHash: dataHash,
            manufacturer: msg.sender,
            exists: true
        });
        emit ProductRegistered(productId, dataHash, msg.sender);
    }

    function recordCustodyEvent(bytes32 productId, bytes32 eventHash) external {
        require(products[productId].exists, "Product not found");
        custodyEvents[productId].push(eventHash);
        emit CustodyEventRecorded(productId, eventHash, msg.sender);
    }

    function getProductHash(bytes32 productId) external view returns (bytes32) {
        require(products[productId].exists, "Product not found");
        return products[productId].dataHash;
    }

    function getCustodyEvents(bytes32 productId) external view returns (bytes32[] memory) {
        require(products[productId].exists, "Product not found");
        return custodyEvents[productId];
    }
}