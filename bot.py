import os
import time
from web3 import Web3
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

# Load and validate environment variables
WEB3_PROVIDER = os.getenv("WEB3_PROVIDER")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
OWNER_ADDRESS = os.getenv("OWNER_ADDRESS")
DEX_ROUTER_ADDRESS = os.getenv("DEX_ROUTER_ADDRESS")
WETH_ADDRESS = os.getenv("WETH_ADDRESS")
TARGET_PROFIT_PERCENTAGE = 5  # Target profit in percentage for snipe
SLIPPAGE_TOLERANCE = 0.5  # Slippage tolerance in percentage
STOP_LOSS_PERCENTAGE = 3  # Stop loss in percentage
TRAILING_STOP_PERCENTAGE = 2  # Trailing stop percentage

if not WEB3_PROVIDER:
    raise ValueError("WEB3_PROVIDER is not set in the .env file.")
if not PRIVATE_KEY:
    raise ValueError("PRIVATE_KEY is not set in the .env file.")
if not OWNER_ADDRESS:
    raise ValueError("OWNER_ADDRESS is not set in the .env file.")
if not Web3.is_address(OWNER_ADDRESS):
    raise ValueError(f"OWNER_ADDRESS '{OWNER_ADDRESS}' is not a valid Ethereum address.")
if not DEX_ROUTER_ADDRESS:
    raise ValueError("DEX_ROUTER_ADDRESS is not set in the .env file.")
if not WETH_ADDRESS:
    raise ValueError("WETH_ADDRESS is not set in the .env file.")

# Connect to Ethereum network
web3 = Web3(Web3.HTTPProvider(WEB3_PROVIDER))
if web3.is_connected():
    print("Connected to Ethereum!")
else:
    raise ConnectionError("Connection failed. Check your WEB3_PROVIDER.")

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger()

# ABI for Uniswap V2 Router and ERC20 token
ROUTER_ABI = [
    # Add relevant Uniswap Router ABI methods here
]

ERC20_ABI = [
    {"anonymous":False,"inputs":[{"indexed":True,"internalType":"address","name":"owner","type":"address"},{"indexed":True,"internalType":"address","name":"spender","type":"address"},{"indexed":False,"internalType":"uint256","name":"value","type":"uint256"}],"name":"Approval","type":"event"},
    {"anonymous":False,"inputs":[{"indexed":False,"internalType":"uint8","name":"version","type":"uint8"}],"name":"Initialized","type":"event"},
    {"anonymous":False,"inputs":[{"indexed":True,"internalType":"address","name":"from","type":"address"},{"indexed":True,"internalType":"address","name":"to","type":"address"},{"indexed":False,"internalType":"uint256","name":"value","type":"uint256"}],"name":"Transfer","type":"event"},
    {"inputs":[{"internalType":"address","name":"owner","type":"address"},{"internalType":"address","name":"spender","type":"address"}],"name":"allowance","outputs":[{"internalType":"uint256","name":"","type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"internalType":"address","name":"spender","type":"address"},{"internalType":"uint256","name":"amount","type":"uint256"}],"name":"approve","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"address","name":"account","type":"address"}],"name":"balanceOf","outputs":[{"internalType":"uint256","name":"","type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"decimals","outputs":[{"internalType":"uint8","name":"","type":"uint8"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"internalType":"address","name":"spender","type":"address"},{"internalType":"uint256","name":"subtractedValue","type":"uint256"}],"name":"decreaseAllowance","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"address","name":"spender","type":"address"},{"internalType":"uint256","name":"addedValue","type":"uint256"}],"name":"increaseAllowance","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"string","name":"name","type":"string"},{"internalType":"string","name":"symbol","type":"string"}],"name":"init","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"uint256","name":"amount","type":"uint256"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"address","name":"to","type":"address"},{"internalType":"uint256","name":"amount","type":"uint256"}],"name":"mintTo","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[],"name":"name","outputs":[{"internalType":"string","name":"","type":"string"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"symbol","outputs":[{"internalType":"string","name":"","type":"string"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"totalSupply","outputs":[{"internalType":"uint256","name":"","type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"internalType":"address","name":"to","type":"address"},{"internalType":"uint256","name":"amount","type":"uint256"}],"name":"transfer","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"nonpayable","type":"function"},
    {"inputs":[{"internalType":"address","name":"from","type":"address"},{"internalType":"address","name":"to","type":"address"},{"internalType":"uint256","name":"amount","type":"uint256"}],"name":"transferFrom","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"nonpayable","type":"function"}
]

# Ensure addresses are checksummed
def checksum_address(address):
    return web3.to_checksum_address(address)

# Track token price
def get_token_price(token_address):
    try:
        amount_in = web3.to_wei(1, 'ether')
        path = [web3.to_checksum_address(token_address), web3.to_checksum_address(WETH_ADDRESS)]
        router = web3.eth.contract(address=checksum_address(DEX_ROUTER_ADDRESS), abi=ROUTER_ABI)
        amounts_out = router.functions.getAmountsOut(amount_in, path).call()
        return web3.from_wei(amounts_out[1], 'ether')
    except Exception as e:
        logger.error(f"Error fetching token price for {token_address}: {e}")
        return None

# Execute a token swap (buy tokens)
def execute_swap(token_address, amount_in_wei):
    try:
        router = web3.eth.contract(address=checksum_address(DEX_ROUTER_ADDRESS), abi=ROUTER_ABI)
        path = [checksum_address(WETH_ADDRESS), checksum_address(token_address)]
        deadline = int(time.time()) + 60 * 10  # 10 minutes

        # Adjust slippage based on tolerance
        slippage = SLIPPAGE_TOLERANCE / 100
        amounts_out = router.functions.getAmountsOut(amount_in_wei, path).call()
        min_amount_out = int(amounts_out[1] * (1 - slippage))

        txn = router.functions.swapExactETHForTokens(
            min_amount_out,  # Minimum amount out after slippage
            path,
            OWNER_ADDRESS,
            deadline
        ).build_transaction({
            'from': OWNER_ADDRESS,
            'value': amount_in_wei,
            'gas': 300000,
            'gasPrice': web3.eth.gas_price,
            'nonce': web3.eth.get_transaction_count(OWNER_ADDRESS),
        })
        signed_txn = web3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        tx_hash = web3.eth.send_raw_transaction(signed_txn.raw_transaction)
        logger.info(f"Swap executed! Transaction hash: {web3.to_hex(tx_hash)}")
    except Exception as e:
        logger.error(f"Error executing swap: {e}")

# Sell token (ETH for token swap)
def sell_token(token_address, amount_in_wei):
    try:
        router = web3.eth.contract(address=checksum_address(DEX_ROUTER_ADDRESS), abi=ROUTER_ABI)
        path = [checksum_address(token_address), checksum_address(WETH_ADDRESS)]
        deadline = int(time.time()) + 60 * 10  # 10 minutes

        # Adjust slippage based on tolerance
        slippage = SLIPPAGE_TOLERANCE / 100
        amounts_out = router.functions.getAmountsOut(amount_in_wei, path).call()
        min_amount_out = int(amounts_out[1] * (1 - slippage))

        txn = router.functions.swapExactTokensForETH(
            min_amount_out,
            0,  # slippage tolerance
            path,
            OWNER_ADDRESS,
            deadline
        ).build_transaction({
            'from': OWNER_ADDRESS,
            'gas': 300000,
            'gasPrice': web3.eth.gas_price,
            'nonce': web3.eth.get_transaction_count(OWNER_ADDRESS),
        })
        signed_txn = web3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        tx_hash = web3.eth.send_raw_transaction(signed_txn.raw_transaction)
        logger.info(f"Token sold! Transaction hash: {web3.to_hex(tx_hash)}")
    except Exception as e:
        logger.error(f"Error selling token: {e}")

# Main function to start the bot
def start_bot():
    # Main bot logic
    while True:
        try:
            # Example: Monitor a token price and execute a swap when conditions are met
            token_address = '0x881a4544C9f8a9D51634d473B2F1217d61939818'  # Replace with actual token address
            price = get_token_price(token_address)
            if price:
                logger.info(f"Current price of token: {price} ETH")
                # Example logic to buy the token
                amount_in_wei = web3.to_wei(0.1, 'ether')  # Example amount to buy
                execute_swap(token_address, amount_in_wei)
            else:
                logger.error(f"Failed to get price for token: {token_address}")

            time.sleep(10)  # Sleep for 10 seconds before checking again

        except Exception as e:
            logger.error(f"Error in bot logic: {e}")
            time.sleep(10)  # Sleep before retrying

if __name__ == "__main__":
    start_bot()
